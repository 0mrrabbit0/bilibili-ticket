import asyncio
import json
import random
import time
from typing import Awaitable, Callable

import httpx
from pydantic import BaseModel

try:
    from api.auth import CONFIG_PATH, load_cookie
    from api.shows import BuyerInfo, get_buyer_list
    from core.client import BiliHttpClient, payload_excerpt
    from core.timing import precise_wait_until
except ModuleNotFoundError:
    from engine.api.auth import CONFIG_PATH, load_cookie
    from engine.api.shows import BuyerInfo, get_buyer_list
    from engine.core.client import BiliHttpClient, payload_excerpt
    from engine.core.timing import precise_wait_until


class GrabStatus(BaseModel):
    status: str
    running: bool
    attempt: int
    max_attempts: int
    interval: float
    concurrency: int = 3
    project_id: int | None = None
    screen_id: int | None = None
    sku_id: int | None = None
    count: int = 1
    buyer_id: int | None = None
    buyer_ids: list[int] = []
    sale_time: str | None = None
    contact_tel: str | None = None
    last_error: str | None = None
    last_order_id: str | None = None
    last_latency_ms: float | None = None
    recent_logs: list[dict] = []


def load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_config(config: dict) -> None:
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


class GrabEngine:
    def __init__(self, config: dict):
        self.config = config
        self.client: BiliHttpClient | None = None
        self.clients: list[BiliHttpClient] = []
        self.running = False
        self.task: asyncio.Task | None = None
        self.attempt = 0
        self.max_attempts = int(config.get("max_attempts", 500))
        self.interval = float(config.get("interval", 1.0))
        self.concurrency = max(1, int(config.get("concurrency", 3)))
        self.proxies = self._normalize_proxies(config.get("proxies", []))
        self.status = "stopped"
        self.last_error: str | None = None
        self.last_order_id: str | None = None
        self.last_latency_ms: float | None = None
        self.buyer: BuyerInfo | None = None
        self.buyers: list[BuyerInfo] = []
        self._stop_requested = False
        self.recent_logs: list[dict] = []

    @staticmethod
    def _ok(data: dict) -> bool:
        if "errno" in data:
            return data["errno"] == 0
        return data.get("code") == 0 or data.get("success") is True

    @staticmethod
    def _errmsg(data: dict) -> str:
        return data.get("errmsg") or data.get("msg") or data.get("message") or str(data)

    def _contact_tel(self) -> str:
        if self.config.get("contact_tel"):
            return str(self.config["contact_tel"])
        return self.buyer.tel if self.buyer else ""

    @staticmethod
    def _normalize_proxies(raw: object) -> list[str]:
        if isinstance(raw, str):
            return [item.strip() for item in raw.replace(",", "\n").splitlines() if item.strip()]
        if isinstance(raw, list):
            return [str(item).strip() for item in raw if str(item).strip()]
        return []

    def _client_for_lane(self, lane: int) -> BiliHttpClient:
        if self.clients:
            return self.clients[lane % len(self.clients)]
        assert self.client is not None
        return self.client

    async def _emit(self, on_event: Callable[[str, dict], Awaitable[None]], event_type: str, data: dict):
        await on_event(event_type, data)

    async def _log(self, on_event: Callable[[str, dict], Awaitable[None]], level: str, message: str):
        entry = {"level": level, "message": message, "source": "grab"}
        self.recent_logs = [*self.recent_logs, entry][-500:]
        await self._emit(on_event, "log_line", entry)

    async def start(self, on_event: Callable[[str, dict], Awaitable[None]]):
        cookie = load_cookie()
        if not cookie:
            self.status = "error"
            self.last_error = "未找到登录 Cookie"
            await self._log(on_event, "error", self.last_error)
            return

        self.running = True
        self._stop_requested = False
        self.status = "starting"
        self.client = None
        self.clients = []

        try:
            await self._log(on_event, "info", "初始化高性能 HTTP 客户端")
            if self.proxies:
                self.clients = [BiliHttpClient(cookie, proxy=proxy) for proxy in self.proxies]
                for index, client in enumerate(self.clients, start=1):
                    await client.prewarm()
                    await self._log(on_event, "debug", f"代理节点 {index} 预热完成")
                await self._log(on_event, "info", f"已配置 {len(self.clients)} 个代理节点")
            else:
                self.client = BiliHttpClient(cookie)
                self.clients = [self.client]
                await self.client.prewarm()
                await self._log(on_event, "info", "连接预热完成")

            self.client = self.clients[0]
            if self.proxies:
                await self._log(on_event, "info", "代理连接预热完成")

            buyers = await get_buyer_list(self.client.client, cookie=self.client.cookie)
            buyer_ids = self.config.get("buyer_ids", [])
            if not buyer_ids and self.config.get("buyer_id"):
                buyer_ids = [self.config["buyer_id"]]
            self.buyers = [buyer for buyer in buyers if buyer.id in buyer_ids] if buyer_ids else (buyers[:1] if buyers else [])
            self.buyer = self.buyers[0] if self.buyers else None
            if self.buyer is None:
                raise RuntimeError("账号下无购票人，请先在会员购添加")
            await self._log(on_event, "info", f"已选择购票人: {', '.join(buyer.name for buyer in self.buyers)}")

            sale_time = self.config.get("sale_time")
            if sale_time:
                await self._log(on_event, "info", f"等待开售时间: {sale_time}")

                async def on_tick(remaining_seconds: float, display: str):
                    await self._emit(
                        on_event,
                        "countdown_tick",
                        {
                            "target_time": sale_time,
                            "remaining_seconds": remaining_seconds,
                            "remaining_display": display,
                        },
                    )

                await precise_wait_until(sale_time, on_tick)

            self.status = "running"
            await self._log(
                on_event,
                "info",
                f"开始抢票 | 最大 {self.max_attempts} 次 | 并发 {self.concurrency} 路 | 间隔 {self.interval}s",
            )
            await self._grab_loop(on_event)
        except asyncio.CancelledError:
            self.status = "stopped"
            self.running = False
            await self._log(on_event, "warning", "抢票任务已取消")
            raise
        except Exception as exc:
            self.status = "error"
            self.running = False
            self.last_error = str(exc)
            await self._log(on_event, "error", f"抢票引擎异常: {exc}")
        finally:
            self.running = False
            closed: set[int] = set()
            for client in self.clients:
                client_id = id(client)
                if client_id in closed:
                    continue
                closed.add(client_id)
                await client.close()
            self.clients = []
            self.client = None

    async def stop(self):
        self._stop_requested = True
        self.running = False
        self.status = "stopped"
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass

    async def _grab_loop(self, on_event: Callable[[str, dict], Awaitable[None]]):
        for attempt in range(1, self.max_attempts + 1):
            if self._stop_requested:
                self.status = "stopped"
                return

            self.attempt = attempt
            started_at = time.perf_counter()
            try:
                tasks = [
                    asyncio.create_task(self._single_attempt(on_event, attempt, lane))
                    for lane in range(self.concurrency)
                ]
                lane_results: list[dict] = []
                success_result: dict | None = None

                for completed in asyncio.as_completed(tasks):
                    result = await completed
                    lane_results.append(result)
                    if result.get("success"):
                        success_result = result
                        break

                pending = [task for task in tasks if not task.done()]
                for task in pending:
                    task.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)

                for task in tasks:
                    if task.done() and not task.cancelled():
                        try:
                            result = task.result()
                        except Exception as exc:
                            lane_results.append(
                                {
                                    "success": False,
                                    "errno": -1,
                                    "message": str(exc),
                                }
                            )
                            continue
                        if result not in lane_results:
                            lane_results.append(result)

                self.last_latency_ms = round((time.perf_counter() - started_at) * 1000, 2)

                if success_result:
                    order_id = str(success_result["order_id"])
                    self.status = "success"
                    self.last_order_id = order_id
                    self.running = False
                    await self._log(on_event, "info", f"抢票成功，订单号: {order_id}")
                    await self._emit(
                        on_event,
                        "grab_result",
                        {
                            "success": True,
                            "attempt": attempt,
                            "order_id": order_id,
                            "latency_ms": self.last_latency_ms,
                        },
                    )
                    return

                last_error = next(
                    (result for result in reversed(lane_results) if not result.get("success")),
                    None,
                )
                if last_error is None:
                    await asyncio.sleep(self.interval)
                    continue

                errno = int(last_error.get("errno", -1))
                message = str(last_error.get("message", "未知错误"))
                await self._emit(
                    on_event,
                    "grab_result",
                    {
                        "success": False,
                        "attempt": attempt,
                        "error_code": errno,
                        "error_message": message,
                        "latency_ms": self.last_latency_ms,
                    },
                )

                delay = await self._handle_error(
                    on_event,
                    attempt,
                    errno,
                    message,
                    last_error.get("raw"),
                )
                if delay is None:
                    return
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                self.status = "stopped"
                self.running = False
                raise
            except httpx.RequestError as exc:
                self.last_error = str(exc)
                await self._log(on_event, "warning", f"#{attempt} 网络异常: {exc}")
                await asyncio.sleep(1.0)

        self.status = "error"
        self.running = False
        self.last_error = f"达到最大尝试次数 {self.max_attempts}"
        await self._log(on_event, "warning", self.last_error)

    async def _single_attempt(
        self,
        on_event: Callable[[str, dict], Awaitable[None]],
        attempt: int,
        lane: int,
    ) -> dict:
        client = self._client_for_lane(lane)
        try:
            token = await self._prepare(client, on_event, lane)
            await asyncio.sleep(random.uniform(0.02, 0.08))
            result = await self._create_order(client, token, on_event, lane)
            is_ok = self._ok(result)
            message = self._errmsg(result)
            errno = result.get("errno", result.get("code", -1))

            if is_ok:
                order_id = str(result.get("data", {}).get("orderId", "?"))
                return {"success": True, "attempt": attempt, "lane": lane, "order_id": order_id}

            return {
                "success": False,
                "attempt": attempt,
                "lane": lane,
                "errno": errno,
                "message": message,
                "raw": result,
            }
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            return {
                "success": False,
                "attempt": attempt,
                "lane": lane,
                "errno": -1,
                "message": str(exc),
            }

    async def _handle_error(
        self,
        on_event: Callable[[str, dict], Awaitable[None]],
        attempt: int,
        errno: int,
        message: str,
        payload: dict | None = None,
    ) -> float | None:
        self.last_error = message

        if "限购" in message or "已存在" in message:
            self.status = "error"
            self.running = False
            await self._log(on_event, "error", f"#{attempt} {message}（请先取消现有订单或等待过期）")
            return None
        if "库存不足" in message or "售罄" in message or "没有票" in message:
            await self._log(on_event, "info", f"#{attempt} 售罄，继续重试")
            return self.interval + random.uniform(0, 0.5)
        if "未开售" in message or "不在" in message:
            await self._log(on_event, "info", f"#{attempt} 尚未开售，快速重试")
            return 0.3
        if "拥堵" in message or errno == 100041:
            await self._log(on_event, "warning", f"#{attempt} 系统拥堵，短暂重试")
            return random.uniform(0.3, 0.8)
        if "慢一点" in message or "频繁" in message or "限流" in message or "请求过快" in message:
            wait = random.uniform(2.0, 4.0)
            await self._log(on_event, "warning", f"#{attempt} 被限流，等待 {wait:.1f}s")
            return wait
        if "token" in message.lower() or errno == 10005:
            await self._log(on_event, "debug", f"#{attempt} Token 过期，立即重新 prepare")
            return 0.2
        if "票价" in message or errno == 100034:
            pay_money = None
            if isinstance(payload, dict):
                data = payload.get("data")
                if isinstance(data, dict) and data.get("pay_money"):
                    pay_money = int(data["pay_money"])
            if pay_money is not None:
                self.config["pay_money"] = pay_money
                save_config(self.config)
                await self._log(on_event, "warning", f"#{attempt} 票价变化，已自动更新为 {pay_money}")
            else:
                await self._log(on_event, "warning", f"#{attempt} 票价变化，尝试自动修正")
            return 0.3
        if "登录" in message or "csrf" in message.lower() or errno == -101:
            self.status = "error"
            self.running = False
            await self._log(on_event, "error", "登录失效，请重新扫码登录")
            return None
        if errno == 83000004:
            self.status = "error"
            self.running = False
            await self._log(on_event, "error", f"#{attempt} 票档不存在（可能已下架）")
            return None
        if errno == 209001:
            self.status = "error"
            self.running = False
            await self._log(
                on_event,
                "error",
                f"#{attempt} 需要联系人信息但未能自动填充，请确认购票人资料完整（姓名+手机号）",
            )
            return None

        await self._log(on_event, "info", f"#{attempt} errno={errno} {message}")
        return self.interval + random.uniform(0, 0.5)

    def _buyer_info_str(self) -> str:
        assert self.buyers
        tel = self._contact_tel()
        return json.dumps(
            [
                {
                    "id": buyer.id,
                    "name": buyer.name,
                    "tel": tel,
                    "id_card_no": buyer.personal_id,
                    "id_type": buyer.id_type,
                    "isBuyerInfoVerified": True,
                    "isBuyerValid": True,
                }
                for buyer in self.buyers
            ]
        )

    def _deliver_info_str(self) -> str:
        assert self.buyer is not None
        tel = self._contact_tel()
        return json.dumps(
            {
                "name": self.buyer.name,
                "tel": tel,
                "addr_id": "",
                "addr": "",
            }
        )

    async def _prepare(
        self,
        client: BiliHttpClient,
        on_event: Callable[[str, dict], Awaitable[None]],
        lane: int = 0,
    ) -> str:
        payload = {
            "count": int(self.config.get("count", 1)),
            "order_type": 1,
            "project_id": self.config["project_id"],
            "screen_id": self.config["screen_id"],
            "sku_id": self.config["sku_id"],
            "token": "",
            "buyer_info": self._buyer_info_str(),
            "deliver_info": self._deliver_info_str(),
            "buyer": self.buyer.name if self.buyer else "",
            "tel": self._contact_tel(),
            "newRisk": True,
            "requestSource": "neul-next",
        }
        try:
            await self._log(
                on_event,
                "debug",
                (
                    f"[lane {lane}] prepare payload: "
                    f"buyer={payload['buyer']} tel={payload['tel']} "
                    f"deliver_info={payload['deliver_info']}"
                ),
            )
            data = await client.post_json(
                "https://show.bilibili.com/api/ticket/order/prepare",
                payload,
                params={"project_id": self.config["project_id"]},
            )
            await self._log(on_event, "debug", f"[lane {lane}] prepare: {payload_excerpt(data, 200)}")
            if self._ok(data) and data.get("data"):
                return data["data"].get("token", "")
            await self._log(on_event, "debug", f"[lane {lane}] prepare 失败: {self._errmsg(data)}")
        except Exception as exc:
            await self._log(on_event, "debug", f"[lane {lane}] prepare 异常: {exc}")
        return ""

    def _build_click_position(self, lane: int, now_ms: int) -> str:
        base_x = 1320 + lane * 12
        base_y = 860 + lane * 7
        down_offset = random.randint(70, 180)
        drag_offset = random.randint(12, 36)
        origin = now_ms - random.randint(900, 2200)
        return json.dumps(
            {
                "x": max(1180, min(1540, base_x + random.randint(-24, 24))),
                "y": max(760, min(940, base_y + random.randint(-18, 18))),
                "origin": origin,
                "now": now_ms,
                "pointer": [
                    {
                        "x": max(1140, min(1500, base_x - down_offset + random.randint(-14, 14))),
                        "y": max(720, min(910, base_y - drag_offset + random.randint(-12, 12))),
                        "t": origin,
                    },
                    {
                        "x": max(1160, min(1520, base_x - random.randint(8, 20))),
                        "y": max(740, min(930, base_y - random.randint(4, 16))),
                        "t": origin + random.randint(120, 320),
                    },
                    {
                        "x": max(1180, min(1540, base_x + random.randint(-6, 8))),
                        "y": max(760, min(940, base_y + random.randint(-6, 6))),
                        "t": now_ms - random.randint(20, 60),
                    },
                ],
            },
            ensure_ascii=False,
        )

    async def _create_order(
        self,
        client: BiliHttpClient,
        token: str,
        on_event: Callable[[str, dict], Awaitable[None]],
        lane: int = 0,
    ) -> dict:
        now_ms = int(time.time() * 1000)
        payload = {
            "project_id": self.config["project_id"],
            "screen_id": self.config["screen_id"],
            "sku_id": self.config["sku_id"],
            "count": int(self.config.get("count", 1)),
            "pay_money": int(self.config.get("pay_money", 0)),
            "order_type": 1,
            "timestamp": now_ms,
            "token": token,
            "buyer_info": self._buyer_info_str(),
            "deliver_info": self._deliver_info_str(),
            "buyer": self.buyer.name if self.buyer else "",
            "tel": self._contact_tel(),
            "deviceId": "",
            "newRisk": True,
            "requestSource": "neul-next",
            "again": 0,
            "id_bind": 0,
            "is_package": 0,
            "package_num": 1,
            "csrf": client.csrf,
            "clickPosition": self._build_click_position(lane, now_ms),
        }
        try:
            await self._log(
                on_event,
                "debug",
                (
                    f"[lane {lane}] createV2 payload: "
                    f"buyer={payload['buyer']} tel={payload['tel']} "
                    f"deliver_info={payload['deliver_info']} "
                    f"clickPosition={payload['clickPosition']}"
                ),
            )
            data = await client.post_json(
                "https://show.bilibili.com/api/ticket/order/createV2",
                payload,
                params={"project_id": self.config["project_id"]},
            )
            await self._log(on_event, "debug", f"[lane {lane}] createV2: {payload_excerpt(data, 300)}")
            return data
        except Exception as exc:
            return {"errno": -1, "errmsg": str(exc)}

    def get_status(self) -> dict:
        return GrabStatus(
            status=self.status,
            running=self.running,
            attempt=self.attempt,
            max_attempts=self.max_attempts,
            interval=self.interval,
            concurrency=self.concurrency,
            project_id=self.config.get("project_id"),
            screen_id=self.config.get("screen_id"),
            sku_id=self.config.get("sku_id"),
            count=int(self.config.get("count", 1)),
            buyer_id=self.config.get("buyer_id"),
            buyer_ids=self.config.get("buyer_ids", []),
            sale_time=self.config.get("sale_time"),
            contact_tel=self.config.get("contact_tel"),
            last_error=self.last_error,
            last_order_id=self.last_order_id,
            last_latency_ms=self.last_latency_ms,
            recent_logs=self.recent_logs,
        ).model_dump()
