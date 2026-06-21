import hashlib
import hmac
import time

try:
    from core.client import BiliHttpClient
except ModuleNotFoundError:
    from engine.core.client import BiliHttpClient


async def init_device_identity(client: BiliHttpClient):
    try:
        response = await client.raw_get("https://api.bilibili.com/x/frontend/finger/spi")
        data = response.json().get("data", {})
        if data.get("b_3"):
            client.set_cookie("buvid3", data["b_3"])
        if data.get("b_4"):
            client.set_cookie("buvid4", data["b_4"])
    except Exception:
        return

    if not client.csrf:
        return

    try:
        timestamp = int(time.time())
        hexsign = hmac.new(b"XgwSnGZ1p", f"ts{timestamp}".encode(), hashlib.sha256).hexdigest()
        response = await client.raw_post_json(
            "https://api.bilibili.com/bapis/bilibili.api.ticket.v1.Ticket/GenWebTicket",
            payload={},
            params={
                "key_id": "ec02",
                "hexsign": hexsign,
                "context[ts]": str(timestamp),
                "csrf": client.csrf,
            },
            headers={"Content-Type": "application/json"},
        )
        ticket = response.json().get("data", {}).get("ticket", "")
        if ticket:
            client.set_cookie("bili_ticket", ticket)
    except Exception:
        return
