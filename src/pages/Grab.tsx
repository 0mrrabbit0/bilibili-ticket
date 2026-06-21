import { useEffect, useMemo, useRef, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Result,
  Space,
  Statistic,
  Typography,
  message,
} from "antd";
import { open as openExternal } from "@tauri-apps/plugin-shell";
import CountdownTimer from "../components/CountdownTimer";
import LiveLog, { type LiveLogEntry } from "../components/LiveLog";
import type { AuthStatus } from "./Login";
import type {
  CountdownTickEvent,
  EventMessage,
  GrabResultEvent,
  LogLineEvent,
  OrderUpdateEvent,
} from "../types/events";

const { Paragraph, Text, Title } = Typography;

interface Props {
  enginePort: number | null;
  authStatus: AuthStatus;
}

interface GrabStatus {
  status: string;
  running: boolean;
  attempt: number;
  max_attempts: number;
  interval: number;
  concurrency: number;
  project_id?: number | null;
  screen_id?: number | null;
  sku_id?: number | null;
  count?: number;
  buyer_id?: number | null;
  buyer_ids?: number[];
  sale_time?: string | null;
  contact_tel?: string | null;
  last_error?: string | null;
  last_order_id?: string | null;
  last_latency_ms?: number | null;
  recent_logs?: LogLineEvent[];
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

function GrabPage({ enginePort, authStatus }: Props) {
  const [grabStatus, setGrabStatus] = useState<GrabStatus | null>(null);
  const [logs, setLogs] = useState<LiveLogEntry[]>([]);
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(null);
  const [latestResult, setLatestResult] = useState<GrabResultEvent | null>(null);
  const [latestOrderUpdate, setLatestOrderUpdate] = useState<OrderUpdateEvent | null>(null);
  const [starting, setStarting] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [messageApi, contextHolder] = message.useMessage();
  const pingTimer = useRef<number | null>(null);

  const baseUrl = enginePort ? `http://127.0.0.1:${enginePort}` : null;

  const appendLog = (entry: LiveLogEntry) => {
    setLogs((previous) => [...previous, entry].slice(-500));
  };

  const refreshStatus = async () => {
    if (!baseUrl) {
      return;
    }
    try {
      const response = await fetch(`${baseUrl}/api/grab/status`);
      const data: GrabStatus = await response.json();
      setGrabStatus(data);
      if (Array.isArray(data.recent_logs)) {
        setLogs(
          data.recent_logs.map((item, index) => ({
            id: `status-${index}-${item.message}`,
            level: item.level,
            message: item.message,
            source: item.source,
            timestamp: null,
          })),
        );
      }
    } catch {
      return;
    }
  };

  useEffect(() => {
    void refreshStatus();
  }, [baseUrl]);

  useEffect(() => {
    if (!baseUrl) {
      return;
    }

    const timer = window.setInterval(() => {
      void refreshStatus();
    }, 1200);

    return () => window.clearInterval(timer);
  }, [baseUrl]);

  useEffect(() => {
    if (!enginePort) {
      return;
    }

    const socket = new WebSocket(`ws://127.0.0.1:${enginePort}/ws`);
    socket.onmessage = (event) => {
      const payload: EventMessage = JSON.parse(event.data);
      if (payload.type === "log_line") {
        const data = payload.data as unknown as LogLineEvent;
        appendLog({
          id: `${payload.timestamp ?? Date.now()}-${Math.random()}`,
          level: data.level,
          message: data.message,
          source: data.source,
          timestamp: payload.timestamp,
        });
        void refreshStatus();
      }
      if (payload.type === "countdown_tick") {
        const data = payload.data as unknown as CountdownTickEvent;
        setRemainingSeconds(data.remaining_seconds);
      }
      if (payload.type === "grab_result") {
        const data = payload.data as unknown as GrabResultEvent;
        setLatestResult(data);
        void refreshStatus();
      }
      if (payload.type === "order_update") {
        const data = payload.data as unknown as OrderUpdateEvent;
        setLatestOrderUpdate(data);
      }
    };

    socket.onopen = () => {
      pingTimer.current = window.setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) {
          socket.send("ping");
        }
      }, 1000);
    };

    return () => {
      if (pingTimer.current !== null) {
        window.clearInterval(pingTimer.current);
      }
      socket.close();
    };
  }, [enginePort]);

  const handleStart = async () => {
    if (!baseUrl) {
      return;
    }
    setStarting(true);
    try {
      const response = await fetch(`${baseUrl}/api/grab/start`, { method: "POST" });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "启动失败");
      }
      await messageApi.success("抢票任务已启动");
      await refreshStatus();
    } catch (error) {
      const text = error instanceof Error ? error.message : "启动失败";
      await messageApi.error(text);
    } finally {
      setStarting(false);
    }
  };

  const handleStop = async () => {
    if (!baseUrl) {
      return;
    }
    setStopping(true);
    try {
      await fetch(`${baseUrl}/api/grab/stop`, { method: "POST" });
      await messageApi.success("已发送停止请求");
      await refreshStatus();
    } catch {
      await messageApi.error("停止失败");
    } finally {
      setStopping(false);
    }
  };

  const summaryItems = useMemo(
    () => [
      { key: "project", label: "项目ID", children: grabStatus?.project_id ?? "-" },
      { key: "screen", label: "场次ID", children: grabStatus?.screen_id ?? "-" },
      { key: "sku", label: "票档ID", children: grabStatus?.sku_id ?? "-" },
      { key: "count", label: "票数", children: grabStatus?.count ?? 1 },
      { key: "concurrency", label: "并发路数", children: grabStatus?.concurrency ?? 1 },
      { key: "buyer", label: "购票人ID", children: grabStatus?.buyer_id ?? "-" },
      {
        key: "buyer_ids",
        label: "购票人列表",
        children: grabStatus?.buyer_ids?.length ? grabStatus.buyer_ids.join(", ") : "-",
      },
      { key: "sale", label: "开售时间", children: grabStatus?.sale_time ?? "立即开始" },
      {
        key: "contact_tel",
        label: "联系手机号",
        children: grabStatus?.contact_tel || "未设置（请在演出页面配置）",
      },
    ],
    [grabStatus],
  );

  return (
    <>
      {contextHolder}
      <Space direction="vertical" size="large" style={{ width: "100%" }}>
        <div>
          <Title level={4}>抢票控制台</Title>
          <Paragraph type="secondary" style={{ marginBottom: 0 }}>
            倒计时、实时日志和引擎状态都会通过 FastAPI sidecar + WebSocket 推送同步。
          </Paragraph>
        </div>

        {!authStatus.logged_in ? (
          <Alert type="warning" showIcon message="请先登录后再启动抢票" />
        ) : null}

        <Card title="当前配置">
          <Descriptions bordered column={1} items={summaryItems} />
        </Card>

        <CountdownTimer
          targetTime={grabStatus?.sale_time}
          remainingSeconds={remainingSeconds}
        />

        <Space size="large" wrap>
          <Statistic title="状态" value={grabStatus?.status ?? "idle"} />
          <Statistic title="当前尝试" value={grabStatus?.attempt ?? 0} />
          <Statistic title="最大次数" value={grabStatus?.max_attempts ?? 0} />
          <Statistic title="最近耗时(ms)" value={grabStatus?.last_latency_ms ?? 0} precision={2} />
        </Space>

        <Space>
          <Button
            type="primary"
            loading={starting}
            disabled={!authStatus.logged_in || grabStatus?.running}
            onClick={() => void handleStart()}
          >
            开始抢票
          </Button>
          <Button danger loading={stopping} disabled={!grabStatus?.running} onClick={() => void handleStop()}>
            停止抢票
          </Button>
        </Space>

        {latestResult?.success ? (
          <Result
            status="success"
            title="抢票成功"
            subTitle={`订单号：${latestResult.order_id ?? "-"}${latestResult.pay_url ? "，请尽快完成支付" : ""}`}
            extra={
              latestResult.pay_url ? (
                <Button type="primary" onClick={() => void openPayment(latestResult.pay_url!)}>
                  立即支付
                </Button>
              ) : undefined
            }
          />
        ) : null}

        {latestOrderUpdate?.order_id ? (
          <Alert
            type="success"
            showIcon
            message={`订单 ${latestOrderUpdate.order_id} 已加入订单列表`}
            description={latestOrderUpdate.pay_url ? "可以点击上方立即支付，或前往订单页继续处理。" : undefined}
          />
        ) : null}

        {grabStatus?.last_error ? (
          <Alert
            type="info"
            showIcon
            message="最近错误"
            description={grabStatus.last_error}
          />
        ) : null}

        <Card title="实时日志">
          <LiveLog logs={logs} />
          <Text type="secondary" style={{ display: "block", marginTop: 12 }}>
            最多保留最近 500 条日志。
          </Text>
        </Card>
      </Space>
    </>
  );
}

export default GrabPage;
