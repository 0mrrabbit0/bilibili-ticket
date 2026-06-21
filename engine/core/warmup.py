import asyncio

try:
    from core.client import BiliHttpClient
    from core.fingerprint import init_device_identity
except ModuleNotFoundError:
    from engine.core.client import BiliHttpClient
    from engine.core.fingerprint import init_device_identity


async def warmup_connections(client: BiliHttpClient):
    async def safe_get(url: str):
        try:
            await client.raw_get(url)
        except Exception:
            return

    await asyncio.gather(
        safe_get("https://show.bilibili.com/"),
        safe_get("https://api.bilibili.com/x/web-interface/nav"),
        return_exceptions=True,
    )
    await init_device_identity(client)
