import asyncio
import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Awaitable, Callable

import httpx


async def get_server_time() -> float:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get("https://api.bilibili.com/x/web-interface/nav")
        date_header = response.headers.get("date")
        if date_header:
            server_time = parsedate_to_datetime(date_header).timestamp()
            return server_time - time.time()
    except Exception:
        return 0.0
    return 0.0


async def precise_wait_until(
    target_time: str,
    on_tick: Callable[[float, str], Awaitable[None]],
):
    target_dt = datetime.strptime(target_time, "%Y-%m-%d %H:%M:%S")
    offset = await get_server_time()
    target_ts = target_dt.timestamp()

    while True:
        remaining = target_ts - (time.time() + offset)
        if remaining <= 0.05:
            break

        minutes, seconds = divmod(max(int(remaining), 0), 60)
        display = f"{minutes:02d}:{seconds:02d}"
        await on_tick(max(remaining, 0.0), display)

        if remaining > 10:
            await asyncio.sleep(1.0)
        elif remaining > 3:
            await asyncio.sleep(0.2)
        else:
            await asyncio.sleep(0.01)

    await on_tick(0.0, "00:00")
