import { useEffect, useMemo, useState } from "react";
import { Alert, Button, Card, Empty, Space, Table, Tag, Typography, message } from "antd";
import { open as openExternal } from "@tauri-apps/plugin-shell";
import type { AuthStatus } from "./Login";
import type { OrderUpdateEvent } from "../types/events";

const { Paragraph, Text, Title } = Typography;

interface Props {
  enginePort: number | null;
  authStatus: AuthStatus;
}

interface OrderInfo {
  order_id: string;
  project_name?: string | null;
  status: string;
  pay_url?: string | null;
  created_at: string;
  expire_at?: string | null;
  pay_money: number;
}

const isTauriRuntime = () =>
  typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

async function openPayment(url: string) {
  if (isTauriRuntime()) {
    try {
      await openExternal(url);
      return;
    } catch {
      // fallback below
    }
  }

  window.open(url, "_blank", "noopener,noreferrer");
}

function paymentRemaining(expireAt?: string | null) {
  if (!expireAt) {
    return "-";
  }
  const remain = Math.max(0, Math.floor((new Date(expireAt).getTime() - Date.now()) / 1000));
  const minutes = Math.floor(remain / 60);
  const seconds = remain % 60;
  return `${minutes.toString().padStart(2, "0")}:${seconds.toString().padStart(2, "0")}`;
}

function statusColor(status: string) {
  if (status.includes("支付")) {
    return "green";
  }
  if (status.includes("取消") || status.includes("超时")) {
    return "red";
  }
  return "orange";
}

function OrdersPage({ enginePort, authStatus }: Props) {
  const [orders, setOrders] = useState<OrderInfo[]>([]);
  const [tick, setTick] = useState(0);
  const [messageApi, contextHolder] = message.useMessage();

  const baseUrl = enginePort ? `http://127.0.0.1:${enginePort}` : null;

  useEffect(() => {
    const timer = window.setInterval(() => setTick((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!baseUrl) {
      return;
    }

    let cancelled = false;

    const loadOrders = async () => {
      try {
        const response = await fetch(`${baseUrl}/api/orders/list`);
        const data: OrderInfo[] = await response.json();
        if (!cancelled) {
          setOrders(data);
        }
      } catch {
        if (!cancelled) {
          setOrders([]);
        }
      }
    };

    void loadOrders();

    return () => {
      cancelled = true;
    };
  }, [baseUrl]);

  useEffect(() => {
    if (!enginePort) {
      return;
    }

    const socket = new WebSocket(`ws://127.0.0.1:${enginePort}/ws`);
    socket.onmessage = (event) => {
      const payload = JSON.parse(event.data) as { type: string; data: OrderUpdateEvent };
      if (payload.type !== "order_update") {
        return;
      }

      setOrders((previous) => {
        const next = [...previous];
        const index = next.findIndex((order) => order.order_id === payload.data.order_id);
        if (index >= 0) {
          next[index] = {
            ...next[index],
            status: payload.data.status,
            pay_url: payload.data.pay_url ?? next[index].pay_url,
          };
        } else {
          next.unshift({
            order_id: payload.data.order_id,
            status: payload.data.status,
            pay_url: payload.data.pay_url ?? null,
            created_at: new Date().toISOString(),
            expire_at: new Date(Date.now() + 15 * 60 * 1000).toISOString(),
            pay_money: 0,
            project_name: null,
          });
        }
        return next;
      });
    };

    return () => socket.close();
  }, [enginePort]);

  const handleCancel = async (orderId: string) => {
    if (!baseUrl) {
      return;
    }
    try {
      const response = await fetch(`${baseUrl}/api/orders/${orderId}/cancel`, { method: "POST" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "取消失败");
      setOrders((previous) =>
        previous.map((order) =>
          order.order_id === orderId
            ? {
                ...order,
                status: data.message?.includes("已过期")
                  ? "已过期"
                  : data.message?.includes("已取消")
                    ? "已取消"
                    : "已取消",
                pay_url: null,
              }
            : order,
        ),
      );
      await messageApi.success(data.message || "订单已取消");
    } catch (err) {
      await messageApi.error(err instanceof Error ? err.message : "取消订单失败");
    }
  };

  const columns = useMemo(
    () => [
      {
        title: "订单号",
        dataIndex: "order_id",
        key: "order_id",
      },
      {
        title: "项目",
        dataIndex: "project_name",
        key: "project_name",
        render: (value: string | null | undefined) => value || "当前会话订单",
      },
      {
        title: "金额",
        dataIndex: "pay_money",
        key: "pay_money",
        render: (value: number) => `¥${(value / 100).toFixed(2)}`,
      },
      {
        title: "状态",
        dataIndex: "status",
        key: "status",
        render: (value: string) => <Tag color={statusColor(value)}>{value}</Tag>,
      },
      {
        title: "支付剩余",
        key: "remaining",
        render: (_: unknown, record: OrderInfo) => {
          void tick;
          return paymentRemaining(record.expire_at);
        },
      },
      {
        title: "操作",
        key: "action",
        render: (_: unknown, record: OrderInfo) => (
          <Space>
            <Button
              type="primary"
              disabled={!record.pay_url}
              onClick={() => record.pay_url && void openPayment(record.pay_url)}
            >
              去支付
            </Button>
            {record.status === "待支付" ? (
              <Button danger onClick={() => void handleCancel(record.order_id)}>
                取消订单
              </Button>
            ) : null}
          </Space>
        ),
      },
    ],
    [tick],
  );

  return (
    <>
      {contextHolder}
      <Space direction="vertical" size="large" style={{ width: "100%" }}>
        <div>
          <Title level={4}>订单管理</Title>
          <Paragraph type="secondary" style={{ marginBottom: 0 }}>
            当前阶段以内存订单列表管理当前会话中的成功订单，并为待支付订单提供支付链接与倒计时提醒。
          </Paragraph>
        </div>

        {!authStatus.logged_in ? (
          <Alert type="warning" showIcon message="请先登录后再查看订单" />
        ) : null}

        {orders.length === 0 ? (
          <Card>
            <Empty description="当前会话还没有成功订单" />
            <Text type="secondary">抢票成功后，订单会自动出现在这里。</Text>
          </Card>
        ) : (
          <Card>
            <Table<OrderInfo>
              rowKey="order_id"
              columns={columns}
              dataSource={orders}
              pagination={false}
            />
          </Card>
        )}
      </Space>
    </>
  );
}

export default OrdersPage;
