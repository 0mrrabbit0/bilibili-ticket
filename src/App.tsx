import { Suspense, lazy, useEffect, useState } from "react";
import { Layout, Menu, Modal, Skeleton, Space, Tag, Typography } from "antd";
import {
  CheckCircleFilled,
  HomeOutlined,
  LoginOutlined,
  OrderedListOutlined,
  SearchOutlined,
  ThunderboltOutlined,
} from "@ant-design/icons";
import { invoke } from "@tauri-apps/api/core";
import ErrorBoundary from "./components/ErrorBoundary";
import StatusPage from "./pages/Status";
import type { EventMessage, GrabResultEvent } from "./types/events";
import type { AuthStatus } from "./pages/Login";

const { Header, Sider, Content } = Layout;
const { Title, Text } = Typography;

type EngineStatus = "connecting" | "online" | "offline";

const LoginPage = lazy(() => import("./pages/Login"));
const ShowsPage = lazy(() => import("./pages/Shows"));
const GrabPage = lazy(() => import("./pages/Grab"));
const OrdersPage = lazy(() => import("./pages/Orders"));

const isTauriRuntime = () =>
  typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

function PageFallback() {
  return (
    <div className="page-loading">
      <Skeleton active paragraph={{ rows: 6 }} />
    </div>
  );
}

function App() {
  const [engineStatus, setEngineStatus] = useState<EngineStatus>("connecting");
  const [enginePort, setEnginePort] = useState<number | null>(null);
  const [currentPage, setCurrentPage] = useState("status");
  const [statusHint, setStatusHint] = useState("等待桌面端启动 Python 引擎");
  const [authStatus, setAuthStatus] = useState<AuthStatus>({ logged_in: false });

  useEffect(() => {
    let stopped = false;

    const connect = async () => {
      if (!isTauriRuntime()) {
        setEngineStatus("connecting");
        setStatusHint("当前为 Vite 预览模式，未托管 Python 引擎");
        return;
      }

      try {
        const port = await invoke<number>("get_engine_port");
        if (stopped) {
          return;
        }

        setEnginePort(port);
        const response = await fetch(`http://127.0.0.1:${port}/health`);

        if (!stopped && response.ok) {
          setEngineStatus("online");
          setStatusHint("桌面端与 Python 引擎已建立连接");
          return;
        }

        if (!stopped) {
          setEngineStatus("offline");
          setStatusHint("健康检查失败，请检查引擎日志");
        }
      } catch {
        if (!stopped) {
          setEngineStatus("connecting");
          setStatusHint("正在等待引擎启动完成");
        }
      }
    };

    const timer = window.setInterval(() => {
      void connect();
    }, 1500);

    void connect();

    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    if (enginePort === null || engineStatus !== "online") {
      return;
    }

    let cancelled = false;

    const checkAuthStatus = async () => {
      try {
        const response = await fetch(`http://127.0.0.1:${enginePort}/api/auth/status`);
        const data: AuthStatus = await response.json();
        if (!cancelled) {
          setAuthStatus(data);
        }
      } catch {
        if (!cancelled) {
          setAuthStatus({ logged_in: false });
        }
      }
    };

    void checkAuthStatus();

    return () => {
      cancelled = true;
    };
  }, [enginePort, engineStatus]);

  useEffect(() => {
    if (!enginePort) {
      return;
    }

    const socket = new WebSocket(`ws://127.0.0.1:${enginePort}/ws`);
    socket.onmessage = (event) => {
      const payload: EventMessage = JSON.parse(event.data);
      if (payload.type !== "grab_result") {
        return;
      }

      const data = payload.data as unknown as GrabResultEvent;
      if (!data.success || !data.order_id) {
        return;
      }

      Modal.success({
        title: "抢票成功！",
        content: `订单号：${data.order_id}，请尽快前往订单页完成支付。`,
        okText: "查看订单",
        onOk: () => {
          setCurrentPage("orders");
        },
        centered: true,
      });

      if ("Notification" in window) {
        const notify = () =>
          new Notification("抢票成功", {
            body: `订单号：${data.order_id}`,
          });

        if (Notification.permission === "granted") {
          notify();
        } else if (Notification.permission !== "denied") {
          void Notification.requestPermission().then((permission) => {
            if (permission === "granted") {
              notify();
            }
          });
        }
      }
    };

    return () => socket.close();
  }, [enginePort]);

  const statusColor =
    engineStatus === "online"
      ? "success"
      : engineStatus === "connecting"
        ? "processing"
        : "error";

  const statusText =
    engineStatus === "online"
      ? "引擎在线"
      : engineStatus === "connecting"
        ? "连接中..."
        : "引擎离线";

  const menuItems = [
    { key: "status", icon: <HomeOutlined />, label: "状态" },
    {
      key: "login",
      icon: authStatus.logged_in ? <CheckCircleFilled style={{ color: "#52c41a" }} /> : <LoginOutlined />,
      label: authStatus.logged_in ? "登录已完成" : "登录",
    },
    { key: "shows", icon: <SearchOutlined />, label: "演出", disabled: !authStatus.logged_in },
    { key: "grab", icon: <ThunderboltOutlined />, label: "抢票", disabled: !authStatus.logged_in },
    { key: "orders", icon: <OrderedListOutlined />, label: "订单", disabled: !authStatus.logged_in },
  ];

  const renderPage = () => {
    if (currentPage === "login") {
      return <LoginPage enginePort={enginePort} onLoginChange={setAuthStatus} />;
    }

    if (currentPage === "shows") {
      return <ShowsPage enginePort={enginePort} authStatus={authStatus} />;
    }

    if (currentPage === "grab") {
      return <GrabPage enginePort={enginePort} authStatus={authStatus} />;
    }

    if (currentPage === "orders") {
      return <OrdersPage enginePort={enginePort} authStatus={authStatus} />;
    }

    return (
      <StatusPage
        engineStatus={engineStatus}
        enginePort={enginePort}
        statusHint={statusHint}
      />
    );
  };

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider width={220} className="app-sider">
        <div className="brand-block">
          <Title level={4} style={{ color: "#FB7299", margin: 0 }}>
            B站抢票助手
          </Title>
          <Text type="secondary">Phase 6 最终交付版</Text>
        </div>
        <Menu
          mode="inline"
          selectedKeys={[currentPage]}
          items={menuItems}
          onClick={({ key }) => setCurrentPage(key)}
        />
        <div className="sider-status">
          <Tag color={statusColor}>{statusText}</Tag>
        </div>
      </Sider>
      <Layout>
        <Header className="app-header">
          <div>
            <Title level={5} style={{ margin: 0 }}>
              Bilibili 抢票助手
            </Title>
            <Text type="secondary">{statusHint}</Text>
          </div>
          <Space>
            <Tag color={statusColor}>{statusText}</Tag>
            {enginePort !== null ? <Tag>端口: {enginePort}</Tag> : null}
          </Space>
        </Header>
        <Content className="app-content">
          <ErrorBoundary>
            <Suspense fallback={<PageFallback />}>
              <div key={currentPage} className="page-shell">
                {renderPage()}
              </div>
            </Suspense>
          </ErrorBoundary>
        </Content>
      </Layout>
    </Layout>
  );
}

export default App;
