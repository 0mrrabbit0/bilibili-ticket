import json
import logging
from datetime import datetime
from urllib.parse import quote

import httpx
from fastapi import HTTPException
from pydantic import BaseModel

try:
    from api.auth import CONFIG_PATH, HEADERS, load_cookie
except ModuleNotFoundError:
    from engine.api.auth import CONFIG_PATH, HEADERS, load_cookie

log = logging.getLogger("shows")


class TicketInfo(BaseModel):
    id: int
    desc: str
    price: int
    price_yuan: float
    sale_flag: str
    clickable: bool
    sale_start: str | None = None
    sale_end: str | None = None
    privilege_type: str | None = None


class ScreenInfo(BaseModel):
    id: int
    name: str
    tickets: list[TicketInfo]
    sale_flag: str
    sale_start: str | None = None


class ProjectDetail(BaseModel):
    id: int
    name: str
    cover: str
    venue: str
    city: str
    sale_time: str | None
    sale_flag: str = "待查询"
    price_low: int | None = None
    price_high: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    screens: list[ScreenInfo]


class BuyerInfo(BaseModel):
    id: int
    name: str
    tel: str
    id_type: int
    personal_id: str


class TicketSelection(BaseModel):
    project_id: int
    screen_id: int
    sku_id: int
    pay_money: int = 0
    count: int = 1
    sale_time: str | None = None
    buyer_ids: list[int] = []
    buyer_id: int | None = None
    contact_tel: str | None = None


def _load_config() -> dict:
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_config(config: dict) -> None:
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _ensure_cookie() -> str:
    cookie = load_cookie()
    if not cookie:
        raise HTTPException(status_code=401, detail="未登录或 Cookie 不存在")
    return cookie


def _ok(payload: dict) -> bool:
    if "errno" in payload:
        return payload["errno"] == 0
    return payload.get("code") == 0 or payload.get("success") is True


def _errmsg(payload: dict) -> str:
    return (
        payload.get("errmsg")
        or payload.get("msg")
        or payload.get("message")
        or "请求失败"
    )


def _sale_flag_text(raw: dict | str | None) -> str:
    if isinstance(raw, dict):
        return (
            raw.get("display_name")
            or raw.get("displayName")
            or raw.get("name")
            or raw.get("text")
            or "未知状态"
        )
    if isinstance(raw, str) and raw:
        return raw
    return "未知状态"


def _normalize_sale_time(raw) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, int):
        if raw <= 0:
            return None
        try:
            return datetime.fromtimestamp(raw).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return None
    if isinstance(raw, float):
        if raw <= 0:
            return None
        try:
            return datetime.fromtimestamp(raw).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return None
    if isinstance(raw, str) and raw:
        return raw
    return None


def _normalize_cover_url(raw: str | None) -> str:
    if not raw:
        return ""
    url = raw.strip()
    if url.startswith("//"):
        return f"https:{url}"
    return url


def _ticket_clickable(ticket: dict) -> bool:
    clickable = ticket.get("clickable")
    if isinstance(clickable, bool):
        return clickable

    sale_flag = _sale_flag_text(ticket.get("sale_flag"))
    return any(keyword in sale_flag for keyword in ("可售", "预售", "购买", "立即"))


def _ticket_privilege(desc: str, sale_flag: str) -> str | None:
    if "大会员" in sale_flag:
        return "大会员"
    if "联票" in desc or "联票" in sale_flag:
        return "联票"
    if "普通" in desc or "普通" in sale_flag:
        return "普通"
    return None


def _parse_ticket(ticket: dict) -> TicketInfo:
    price = int(ticket.get("price") or 0)
    desc = ticket.get("desc") or ticket.get("screen_name") or "未命名票档"
    sale_flag = _sale_flag_text(ticket.get("sale_flag"))
    return TicketInfo(
        id=int(ticket["id"]),
        desc=desc,
        price=price,
        price_yuan=round(price / 100, 2),
        sale_flag=sale_flag,
        clickable=_ticket_clickable(ticket),
        sale_start=_normalize_sale_time(ticket.get("sale_start") or ticket.get("saleStart")),
        sale_end=_normalize_sale_time(ticket.get("sale_end") or ticket.get("saleEnd")),
        privilege_type=_ticket_privilege(desc, sale_flag),
    )


def _parse_screen(screen: dict) -> ScreenInfo:
    tickets = [_parse_ticket(ticket) for ticket in screen.get("ticket_list", [])]
    return ScreenInfo(
        id=int(screen["id"]),
        name=screen.get("name") or "未命名场次",
        tickets=tickets,
        sale_flag=_sale_flag_text(screen.get("saleFlag")),
        sale_start=_normalize_sale_time(screen.get("sale_start") or screen.get("saleStart")),
    )


def _pick_value(item: dict, *keys: str) -> str:
    for key in keys:
        value = item.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def _summary_project(item: dict) -> ProjectDetail:
    project_id = int(item.get("id") or item.get("project_id") or item.get("projectId") or 0)
    return ProjectDetail(
        id=project_id,
        name=_pick_value(item, "name", "project_name", "title") or "未命名演出",
        cover=_normalize_cover_url(
            _pick_value(item, "cover", "performance_image", "img", "image_url")
        ),
        venue=_pick_value(item, "venue_name", "venue", "place"),
        city=_pick_value(item, "city_name", "city"),
        sale_time=(
            _normalize_sale_time(item.get("sale_begin"))
            or _normalize_sale_time(item.get("sale_time"))
            or _normalize_sale_time(item.get("saleStart"))
            or _normalize_sale_time(item.get("start_time"))
        ),
        sale_flag=_sale_flag_text(item.get("sale_flag")) if item.get("sale_flag") else "待查询",
        price_low=int(item["price_low"]) if item.get("price_low") else None,
        price_high=int(item["price_high"]) if item.get("price_high") else None,
        start_time=_normalize_sale_time(item.get("start_time")) or item.get("start_time"),
        end_time=_normalize_sale_time(item.get("end_time")) or item.get("end_time"),
        screens=[],
    )


async def get_project_detail(
    client: httpx.AsyncClient,
    project_id: int,
    cookie: str | None = None,
) -> ProjectDetail:
    auth_cookie = cookie or _ensure_cookie()
    response = await client.get(
        "https://show.bilibili.com/api/ticket/project/getV2",
        params={"id": project_id, "version": 134},
        headers={
            **HEADERS,
            "Cookie": auth_cookie,
            "Referer": "https://show.bilibili.com/",
            "Origin": "https://show.bilibili.com",
        },
    )
    payload = response.json()
    if not _ok(payload):
        raise HTTPException(status_code=400, detail=f"获取项目失败: {_errmsg(payload)}")

    data = payload["data"]
    venue_info = data.get("venue_info") or {}
    screens = [_parse_screen(screen) for screen in data.get("screen_list", [])]

    return ProjectDetail(
        id=int(data.get("id") or project_id),
        name=data.get("name") or "未命名演出",
        cover=_normalize_cover_url(data.get("cover") or data.get("performance_image") or ""),
        venue=venue_info.get("name") or data.get("venue_name") or "",
        city=venue_info.get("city_name") or data.get("city") or "",
        sale_time=_normalize_sale_time(data.get("sale_begin") or data.get("sale_time")),
        sale_flag=_sale_flag_text(data.get("sale_flag")) if data.get("sale_flag") else (
            screens[0].sale_flag if screens else "待查询"
        ),
        price_low=int(data["price_low"]) if data.get("price_low") else None,
        price_high=int(data["price_high"]) if data.get("price_high") else None,
        start_time=_normalize_sale_time(data.get("start_time")) or data.get("start_time"),
        end_time=_normalize_sale_time(data.get("end_time")) or data.get("end_time"),
        screens=screens,
    )


async def search_shows(
    client: httpx.AsyncClient,
    keyword: str,
    cookie: str | None = None,
    page: int = 1,
    pagesize: int = 20,
) -> list[ProjectDetail]:
    auth_cookie = cookie or _ensure_cookie()
    url = "https://show.bilibili.com/api/ticket/search/list"
    params = {
        "keyword": keyword,
        "page": page,
        "pagesize": pagesize,
        "version": 134,
        "platform": "web",
    }
    headers = {
        **HEADERS,
        "Cookie": auth_cookie,
        "Referer": f"https://show.bilibili.com/platform/search.html?searchValue={quote(keyword)}",
        "Origin": "https://show.bilibili.com",
    }
    try:
        response = await client.get(url, params=params, headers=headers)
        payload = response.json()
        data = payload.get("data") or {}
        log.info(
            "搜索 %r: code=%s, errno=%s, keys=%s",
            keyword,
            payload.get("code"),
            payload.get("errno"),
            list(data.keys()) if isinstance(data, dict) else type(data).__name__,
        )
        if not _ok(payload):
            log.warning("搜索接口返回错误: %s; body=%s", _errmsg(payload), response.text[:500])
            return []

        raw_items = (
            data
            if isinstance(data, list)
            else (data.get("result") or data.get("list") or [])
        )
        projects = [
            _summary_project(item)
            for item in raw_items
            if isinstance(item, dict) and (item.get("id") or item.get("project_id") or item.get("projectId"))
        ]
        if not projects:
            log.warning("搜索 %r 未返回项目; body=%s", keyword, response.text[:500])
        return projects
    except Exception as exc:
        log.warning("搜索异常: %s", exc)
        return []


async def get_show_list(
    client: httpx.AsyncClient,
    project_id: int | None = None,
    keyword: str | None = None,
) -> list[ProjectDetail]:
    if project_id is None and keyword:
        normalized = keyword.strip()
        if normalized.isdigit():
            project_id = int(normalized)
        else:
            projects = await search_shows(client, normalized)
            if projects:
                return projects
            raise HTTPException(
                status_code=404,
                detail="未找到匹配演出；如果搜索接口不可用，请先在 show.bilibili.com 找到 project_id 后直接输入数字搜索。",
            )

    if project_id is None:
        return []

    return [await get_project_detail(client, project_id)]


async def get_buyer_list(
    client: httpx.AsyncClient,
    cookie: str | None = None,
) -> list[BuyerInfo]:
    auth_cookie = cookie or _ensure_cookie()
    response = await client.get(
        "https://show.bilibili.com/api/ticket/buyer/list",
        headers={
            **HEADERS,
            "Cookie": auth_cookie,
            "Referer": "https://show.bilibili.com/",
            "Origin": "https://show.bilibili.com",
        },
    )
    payload = response.json()
    if not _ok(payload):
        raise HTTPException(status_code=400, detail=f"获取购票人失败: {_errmsg(payload)}")

    buyers = payload.get("data", {}).get("list", [])
    return [
        BuyerInfo(
            id=int(buyer["id"]),
            name=buyer.get("name") or "未命名购票人",
            tel=buyer.get("tel") or "",
            id_type=int(buyer.get("id_type") or 0),
            personal_id=buyer.get("personal_id") or "",
        )
        for buyer in buyers
    ]


def save_ticket_selection(selection: TicketSelection) -> None:
    config = _load_config()
    config["project_id"] = selection.project_id
    config["screen_id"] = selection.screen_id
    config["sku_id"] = selection.sku_id
    config["pay_money"] = selection.pay_money
    config["count"] = selection.count
    if selection.sale_time is not None:
        config["sale_time"] = selection.sale_time
    if selection.buyer_ids:
        config["buyer_ids"] = selection.buyer_ids
        config["buyer_id"] = selection.buyer_ids[0]
    elif selection.buyer_id is not None:
        config["buyer_id"] = selection.buyer_id
        config["buyer_ids"] = [selection.buyer_id]
    if selection.contact_tel is not None:
        config["contact_tel"] = selection.contact_tel
    _save_config(config)
