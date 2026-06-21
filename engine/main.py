import argparse
import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

try:
    from api.auth import (
        AuthStatus,
        PollResult,
        QRGenerateResult,
        check_login_status,
        clear_cookie,
        generate_qr,
        poll_qr,
    )
    from api.grab import GrabEngine, load_config as load_grab_config
    from api.orders import OrderInfo, OrderManager
    from api.shows import (
        BuyerInfo,
        ProjectDetail,
        ScreenInfo,
        TicketSelection,
        get_buyer_list,
        get_project_detail,
        get_show_list,
        save_ticket_selection,
    )
    from models.events import EngineStatusEvent, EventMessage
except ModuleNotFoundError:
    from engine.api.auth import (
        AuthStatus,
        PollResult,
        QRGenerateResult,
        check_login_status,
        clear_cookie,
        generate_qr,
        poll_qr,
    )
    from engine.api.grab import GrabEngine, load_config as load_grab_config
    from engine.api.orders import OrderInfo, OrderManager
    from engine.api.shows import (
        BuyerInfo,
        ProjectDetail,
        ScreenInfo,
        TicketSelection,
        get_buyer_list,
        get_project_detail,
        get_show_list,
        save_ticket_selection,
    )
    from engine.models.events import EngineStatusEvent, EventMessage

connections: list[WebSocket] = []
grab_engine: GrabEngine | None = None
order_manager = OrderManager()


class ContactTelUpdate(BaseModel):
    contact_tel: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = httpx.AsyncClient(http2=True, timeout=10.0)
    yield
    await app.state.http_client.aclose()
    for ws in list(connections):
        await ws.close()


app = FastAPI(title="Bilibili Ticket Engine", version="0.6.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": "0.6.0"}


@app.post("/api/auth/qr/generate")
async def api_qr_generate() -> QRGenerateResult:
    return await generate_qr(app.state.http_client)


@app.get("/api/auth/qr/poll/{qrcode_key}")
async def api_qr_poll(qrcode_key: str) -> PollResult:
    result = await poll_qr(app.state.http_client, qrcode_key)
    await broadcast(
        EventMessage(
            type="login_status",
            data={"status": result.status, "message": result.message},
        )
    )
    return result


@app.get("/api/auth/status")
async def api_auth_status() -> AuthStatus:
    return await check_login_status(app.state.http_client)


@app.post("/api/auth/logout")
async def api_auth_logout() -> dict[str, str]:
    clear_cookie()
    await broadcast(
        EventMessage(
            type="login_status",
            data={"status": "pending", "message": "已退出登录"},
        )
    )
    return {"status": "ok"}


@app.get("/api/shows/list")
async def api_get_show_list(
    project_id: int | None = None,
    keyword: str | None = None,
) -> list[ProjectDetail]:
    return await get_show_list(app.state.http_client, project_id, keyword)


@app.get("/api/shows/buyers")
async def api_get_buyers() -> list[BuyerInfo]:
    return await get_buyer_list(app.state.http_client)


@app.get("/api/shows/{project_id}")
async def api_get_project(project_id: int) -> ProjectDetail:
    return await get_project_detail(app.state.http_client, project_id)


@app.get("/api/shows/{project_id}/screens")
async def api_get_screens(project_id: int) -> list[ScreenInfo]:
    project = await get_project_detail(app.state.http_client, project_id)
    return project.screens


@app.post("/api/shows/select")
async def api_select_ticket(body: TicketSelection) -> dict[str, str]:
    save_ticket_selection(body)
    return {"status": "ok"}


@app.post("/api/config/contact_tel")
async def api_update_contact_tel(body: ContactTelUpdate) -> dict[str, str]:
    try:
        from api.shows import _load_config, _save_config
    except ModuleNotFoundError:
        from engine.api.shows import _load_config, _save_config

    config = _load_config()
    config["contact_tel"] = body.contact_tel
    _save_config(config)
    return {"status": "ok"}


@app.post("/api/grab/start")
async def api_grab_start() -> dict[str, str]:
    global grab_engine

    config = load_grab_config()
    required_keys = ("cookie", "project_id", "screen_id", "sku_id")
    missing = [key for key in required_keys if not config.get(key)]
    if missing:
        raise HTTPException(status_code=400, detail=f"缺少抢票配置: {', '.join(missing)}")

    if grab_engine is not None and grab_engine.running:
        raise HTTPException(status_code=400, detail="抢票任务已在运行中")

    grab_engine = GrabEngine(config)

    async def on_event(event_type: str, data: dict):
        if event_type == "grab_result" and data.get("success") and data.get("order_id"):
            order = order_manager.add_order(
                order_id=str(data["order_id"]),
                project_name=None,
                pay_money=int(config.get("pay_money", 0)),
            )
            data["pay_url"] = order.pay_url
            await broadcast(
                EventMessage(
                    type="order_update",
                    data={
                        "order_id": order.order_id,
                        "status": order.status,
                        "pay_url": order.pay_url,
                        "remaining_seconds": 15 * 60,
                    },
                )
            )
        await broadcast(EventMessage(type=event_type, data=data))

    grab_engine.task = asyncio.create_task(grab_engine.start(on_event))
    return {"status": "ok"}


@app.post("/api/grab/stop")
async def api_grab_stop() -> dict[str, str]:
    global grab_engine
    if grab_engine is None:
        return {"status": "ok"}
    await grab_engine.stop()
    return {"status": "ok"}


@app.get("/api/grab/status")
async def api_grab_status() -> dict:
    if grab_engine is None:
        return GrabEngine(load_grab_config()).get_status()
    return grab_engine.get_status()


@app.get("/api/orders/list")
async def api_orders_list() -> list[OrderInfo]:
    return order_manager.get_orders()


@app.get("/api/orders/{order_id}")
async def api_get_order(order_id: str) -> OrderInfo:
    return order_manager.find_order(order_id)


@app.post("/api/orders/{order_id}/cancel")
async def api_cancel_order(order_id: str) -> dict[str, str]:
    try:
        from api.auth import load_cookie
    except ModuleNotFoundError:
        from engine.api.auth import load_cookie

    from http.cookies import SimpleCookie

    cookie = load_cookie()
    if not cookie:
        raise HTTPException(status_code=401, detail="未登录")

    sc = SimpleCookie()
    sc.load(cookie)
    csrf = sc["bili_jct"].value if "bili_jct" in sc else ""

    msg = await order_manager.cancel_order_remote(
        order_id,
        app.state.http_client,
        cookie,
        csrf,
    )
    return {"status": "ok", "message": msg}


@app.post("/api/orders/{order_id}/pay-url")
async def api_get_pay_url(order_id: str) -> dict[str, str]:
    order = order_manager.find_order(order_id)
    return {"url": order.pay_url or order_manager.get_pay_url(order_id)}


@app.get("/api/proxy/image")
async def api_proxy_image(url: str) -> Response:
    if not url or not url.startswith("http"):
        raise HTTPException(status_code=400, detail="无效的图片 URL")
    try:
        response = await app.state.http_client.get(
            url,
            headers={
                "Referer": "https://show.bilibili.com/",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126.0.0.0 Safari/537.36"
                ),
            },
        )
        return Response(
            content=response.content,
            media_type=response.headers.get("content-type", "image/jpeg"),
        )
    except Exception:
        raise HTTPException(status_code=502, detail="图片代理请求失败")


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    connections.append(ws)
    await ws.send_json(
        EventMessage(
            type="engine_status",
            data=EngineStatusEvent(status="online", version="0.6.0").model_dump(),
        ).model_dump(mode="json")
    )
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if ws in connections:
            connections.remove(ws)


async def broadcast(event: EventMessage) -> None:
    stale_connections: list[WebSocket] = []
    for ws in connections:
        try:
            await ws.send_json(event.model_dump(mode="json"))
        except Exception:
            stale_connections.append(ws)

    for ws in stale_connections:
        if ws in connections:
            connections.remove(ws)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9527)
    args = parser.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="info")
