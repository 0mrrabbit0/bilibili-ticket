import base64
import io
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import qrcode
from pydantic import BaseModel

CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com",
}


class QRGenerateResult(BaseModel):
    qr_url: str
    qrcode_key: str
    qr_image_base64: str


class PollResult(BaseModel):
    status: str
    message: str
    cookie: str | None = None


class AuthStatus(BaseModel):
    logged_in: bool
    username: str | None = None
    uid: int | None = None
    face_url: str | None = None


def _load_config() -> dict:
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def load_cookie() -> str | None:
    cookie = _load_config().get("cookie")
    return cookie if isinstance(cookie, str) and cookie else None


def save_cookie(cookie: str) -> None:
    config = _load_config()
    config["cookie"] = cookie
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def clear_cookie() -> None:
    config = _load_config()
    if "cookie" in config:
        config.pop("cookie", None)
        CONFIG_PATH.write_text(
            json.dumps(config, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


async def generate_qr(client: httpx.AsyncClient) -> QRGenerateResult:
    url = "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
    response = await client.get(url, headers=HEADERS)
    payload = response.json()
    if payload.get("code") != 0:
        raise ValueError(f"生成二维码失败: {payload.get('message', '')}")

    qr_url = payload["data"]["url"]
    qrcode_key = payload["data"]["qrcode_key"]

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=8,
        border=2,
    )
    qr.add_data(qr_url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    qr_image_base64 = base64.b64encode(buffer.getvalue()).decode("ascii")

    return QRGenerateResult(
        qr_url=qr_url,
        qrcode_key=qrcode_key,
        qr_image_base64=qr_image_base64,
    )


async def poll_qr(client: httpx.AsyncClient, qrcode_key: str) -> PollResult:
    url = "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"
    response = await client.get(
        url,
        params={"qrcode_key": qrcode_key},
        headers=HEADERS,
    )
    payload = response.json().get("data", {})
    code = payload.get("code")

    if code == 0:
        cookies = dict(response.cookies)
        parsed = parse_qs(urlparse(payload.get("url", "")).query)
        for key, value in parsed.items():
            if key not in cookies and value:
                cookies[key] = value[0]

        cookie_str = "; ".join(f"{key}={value}" for key, value in cookies.items())
        save_cookie(cookie_str)
        return PollResult(status="confirmed", message="登录成功", cookie=cookie_str)
    if code == 86090:
        return PollResult(status="scanned", message="已扫码，请在手机上确认")
    if code == 86038:
        return PollResult(status="expired", message="二维码已过期")
    if code == 86101:
        return PollResult(status="pending", message="等待扫码")
    return PollResult(status="error", message=f"未知状态: {code}")


async def check_login_status(
    client: httpx.AsyncClient,
    cookie: str | None = None,
) -> AuthStatus:
    stored_cookie = cookie or load_cookie()
    if not stored_cookie:
        return AuthStatus(logged_in=False)

    try:
        response = await client.get(
            "https://api.bilibili.com/x/web-interface/nav",
            headers={**HEADERS, "Cookie": stored_cookie},
        )
        payload = response.json()
        data = payload.get("data", {})
        if payload.get("code") == 0 and data.get("isLogin"):
            return AuthStatus(
                logged_in=True,
                username=data.get("uname"),
                uid=data.get("mid"),
                face_url=data.get("face"),
            )
    except Exception:
        pass
    return AuthStatus(logged_in=False)
