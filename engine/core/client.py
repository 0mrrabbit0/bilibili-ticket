import json
from http.cookies import SimpleCookie

import httpx

try:
    from api.auth import HEADERS
except ModuleNotFoundError:
    from engine.api.auth import HEADERS


def parse_cookie_string(raw: str) -> dict[str, str]:
    cookie = SimpleCookie()
    cookie.load(raw)
    return {key: morsel.value for key, morsel in cookie.items()}


class BiliHttpClient:
    def __init__(self, cookie: str, proxy: str | None = None):
        self.cookie = cookie
        self.cookies = parse_cookie_string(cookie)
        self.csrf = self.cookies.get("bili_jct", "")
        client_kwargs: dict = {
            "http2": True,
            "timeout": httpx.Timeout(8.0, connect=5.0),
            "limits": httpx.Limits(max_connections=30, max_keepalive_connections=10),
            "headers": {
                **HEADERS,
                "Cookie": cookie,
                "Referer": "https://show.bilibili.com/",
                "Origin": "https://show.bilibili.com",
                "Content-Type": "application/json",
            },
        }
        if proxy:
            client_kwargs["proxy"] = proxy
        self.client = httpx.AsyncClient(
            **client_kwargs,
        )

    async def prewarm(self):
        try:
            from core.warmup import warmup_connections
        except ModuleNotFoundError:
            from engine.core.warmup import warmup_connections

        await warmup_connections(self)

    async def raw_get(
        self,
        url: str,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> httpx.Response:
        merged_headers = dict(self.client.headers)
        if headers:
            merged_headers.update(headers)
        return await self.client.get(url, params=params, headers=merged_headers)

    async def raw_post_json(
        self,
        url: str,
        payload: dict,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> httpx.Response:
        merged_headers = dict(self.client.headers)
        if headers:
            merged_headers.update(headers)
        return await self.client.post(url, json=payload, params=params, headers=merged_headers)

    async def get(
        self,
        url: str,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> dict:
        response = await self.raw_get(url, params=params, headers=headers)
        return response.json()

    async def post_json(
        self,
        url: str,
        payload: dict,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> dict:
        response = await self.raw_post_json(url, payload, params=params, headers=headers)
        return response.json()

    def set_cookie(self, key: str, value: str) -> None:
        self.cookies[key] = value
        self.cookie = "; ".join(f"{name}={content}" for name, content in self.cookies.items())
        self.client.headers["Cookie"] = self.cookie
        if key == "bili_jct":
            self.csrf = value

    async def close(self):
        await self.client.aclose()


def payload_excerpt(payload: dict, limit: int = 300) -> str:
    return json.dumps(payload, ensure_ascii=False)[:limit]
