from datetime import datetime, timedelta

import httpx
from fastapi import HTTPException
from pydantic import BaseModel


class OrderInfo(BaseModel):
    order_id: str
    project_name: str | None = None
    status: str
    pay_url: str | None
    created_at: str
    expire_at: str | None
    pay_money: int


class OrderManager:
    def __init__(self):
        self.orders: list[OrderInfo] = []

    def add_order(
        self,
        order_id: str,
        project_name: str | None = None,
        pay_money: int = 0,
        status: str = "待支付",
    ) -> OrderInfo:
        existing = self.find_order(order_id, raise_on_missing=False)
        if existing is not None:
            return existing

        created_at = datetime.now()
        order = OrderInfo(
            order_id=order_id,
            project_name=project_name,
            status=status,
            pay_url=self.get_pay_url(order_id),
            created_at=created_at.isoformat(),
            expire_at=(created_at + timedelta(minutes=15)).isoformat(),
            pay_money=pay_money,
        )
        self.orders.insert(0, order)
        return order

    def get_orders(self) -> list[OrderInfo]:
        return self.orders

    def find_order(self, order_id: str, raise_on_missing: bool = True) -> OrderInfo | None:
        for order in self.orders:
            if order.order_id == order_id:
                return order
        if raise_on_missing:
            raise HTTPException(status_code=404, detail="订单不存在")
        return None

    def get_pay_url(self, order_id: str) -> str:
        return f"https://show.bilibili.com/platform/orderDetail.html?order_id={order_id}"

    def cancel_order(self, order_id: str) -> OrderInfo:
        order = self.find_order(order_id)
        order.status = "已取消"
        order.pay_url = None
        return order

    async def cancel_order_remote(
        self,
        order_id: str,
        client: httpx.AsyncClient,
        cookie: str,
        csrf: str,
    ) -> str:
        order = self.find_order(order_id)
        try:
            response = await client.get(
                "https://show.bilibili.com/api/ticket/order/cancel",
                params={"order_id": order_id, "csrf": csrf},
                headers={
                    "Cookie": cookie,
                    "Referer": "https://show.bilibili.com/",
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/126.0.0.0 Safari/537.36"
                    ),
                },
            )
            data = response.json()
            if data.get("errno") == 0:
                order.status = "已取消"
                order.pay_url = None
                return "订单已成功取消"
            msg = data.get("msg") or data.get("message") or "取消失败"
            if data.get("errno") == 83000004:
                order.status = "已过期"
                order.pay_url = None
            return msg
        except Exception as exc:
            return f"取消请求失败: {exc}"
