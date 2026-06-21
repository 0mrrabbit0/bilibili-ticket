from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class EventMessage(BaseModel):
    type: Literal[
        "engine_status",
        "log_line",
        "countdown_tick",
        "grab_result",
        "login_status",
        "order_update",
    ]
    data: dict
    timestamp: datetime | None = Field(default_factory=datetime.utcnow)


class EngineStatusEvent(BaseModel):
    status: Literal["online", "offline", "starting"]
    version: str


class LogLineEvent(BaseModel):
    level: Literal["debug", "info", "warning", "error"]
    message: str
    source: str = "engine"


class CountdownTickEvent(BaseModel):
    target_time: str
    remaining_seconds: float
    remaining_display: str


class GrabResultEvent(BaseModel):
    success: bool
    attempt: int
    order_id: str | None = None
    pay_url: str | None = None
    error_code: int | None = None
    error_message: str | None = None
    latency_ms: float | None = None


class LoginStatusEvent(BaseModel):
    status: Literal["pending", "scanned", "confirmed", "expired", "error"]
    qr_url: str | None = None


class OrderUpdateEvent(BaseModel):
    order_id: str
    status: str
    pay_url: str | None = None
    remaining_seconds: float | None = None
