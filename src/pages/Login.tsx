import { useCallback, useEffect, useRef, useState } from "react";
import {
  Avatar,
  Badge,
  Button,
  Card,
  Descriptions,
  Result,
  Space,
  Spin,
  Typography,
} from "antd";
import {
  CheckCircleOutlined,
  LogoutOutlined,
  QrcodeOutlined,
  ReloadOutlined,
  UserOutlined,
} from "@ant-design/icons";

const { Title, Text } = Typography;

export interface AuthStatus {
  logged_in: boolean;
  username?: string;
  uid?: number;
  face_url?: string;
}

interface Props {
  enginePort: number | null;
  onLoginChange: (status: AuthStatus) => void;
}

type LoginPhase =
  | "checking"
  | "logged_in"
  | "idle"
  | "showing_qr"
  | "scanned"
  | "success"
  | "expired"
  | "error";

function LoginPage({ enginePort, onLoginChange }: Props) {
  const [phase, setPhase] = useState<LoginPhase>("checking");
  const [qrImage, setQrImage] = useState<string | null>(null);
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null);
  const [message, setMessage] = useState("");
  const pollTimer = useRef<number | null>(null);

  const baseUrl = enginePort ? `http://127.0.0.1:${enginePort}` : null;

  const stopPolling = useCallback(() => {
    if (pollTimer.current !== null) {
      window.clearInterval(pollTimer.current);
      pollTimer.current = null;
    }
  }, []);

  const checkExisting = useCallback(async () => {
    if (!baseUrl) {
      setPhase("idle");
      return;
    }

    try {
      const response = await fetch(`${baseUrl}/api/auth/status`);
      const data: AuthStatus = await response.json();
      setAuthStatus(data);
      onLoginChange(data);
      setPhase(data.logged_in ? "logged_in" : "idle");
    } catch {
      setPhase("idle");
    }
  }, [baseUrl, onLoginChange]);

  useEffect(() => {
    void checkExisting();
  }, [checkExisting]);

  const startLogin = async () => {
    if (!baseUrl) {
      setPhase("error");
      setMessage("当前未连接 Python 引擎，请先启动桌面端");
      return;
    }

    stopPolling();
    setPhase("showing_qr");
    setMessage("");

    try {
      const response = await fetch(`${baseUrl}/api/auth/qr/generate`, {
        method: "POST",
      });
      const data = await response.json();
      setQrImage(data.qr_image_base64);

      pollTimer.current = window.setInterval(async () => {
        try {
          const pollResponse = await fetch(
            `${baseUrl}/api/auth/qr/poll/${data.qrcode_key}`,
          );
          const pollData = await pollResponse.json();

          if (pollData.status === "confirmed") {
            stopPolling();
            setPhase("success");
            setMessage("登录成功");
            await checkExisting();
            window.setTimeout(() => {
              setPhase("logged_in");
            }, 1500);
            return;
          }

          if (pollData.status === "scanned") {
            setPhase("scanned");
            setMessage("已扫码，请在手机上确认");
            return;
          }

          if (pollData.status === "expired") {
            stopPolling();
            setPhase("expired");
            setMessage("二维码已过期，请重新生成");
            return;
          }

          if (pollData.status === "error") {
            stopPolling();
            setPhase("error");
            setMessage(pollData.message || "登录状态异常");
          }
        } catch {
          // Keep polling on transient network failures.
        }
      }, 1500);
    } catch {
      setPhase("error");
      setMessage("生成二维码失败，请检查引擎连接");
    }
  };

  const handleLogout = async () => {
    if (!baseUrl) {
      return;
    }

    try {
      await fetch(`${baseUrl}/api/auth/logout`, { method: "POST" });
    } catch {
      // Ignore and reset local state optimistically.
    }

    stopPolling();
    setAuthStatus(null);
    setPhase("idle");
    setMessage("");
    onLoginChange({ logged_in: false });
  };

  useEffect(() => {
    return () => stopPolling();
  }, [stopPolling]);

  if (phase === "checking") {
    return <Result icon={<Spin size="large" />} title="检查登录状态..." />;
  }

  if (phase === "logged_in" && authStatus?.logged_in) {
    return (
      <Card title="账号信息">
        <Descriptions column={1} bordered>
          <Descriptions.Item label="头像">
            <Avatar
              src={authStatus.face_url}
              icon={<UserOutlined />}
              size={48}
            />
          </Descriptions.Item>
          <Descriptions.Item label="用户名">
            {authStatus.username ?? "-"}
          </Descriptions.Item>
          <Descriptions.Item label="UID">
            {authStatus.uid ?? "-"}
          </Descriptions.Item>
          <Descriptions.Item label="状态">
            <Badge status="success" text="已登录" />
          </Descriptions.Item>
        </Descriptions>
        <div style={{ marginTop: 16, textAlign: "right" }}>
          <Button danger icon={<LogoutOutlined />} onClick={handleLogout}>
            退出登录
          </Button>
        </div>
      </Card>
    );
  }

  return (
    <Card>
      <div style={{ textAlign: "center", padding: "24px 0" }}>
        <Title level={4}>B站扫码登录</Title>

        {(phase === "idle" || phase === "expired" || phase === "error") && (
          <Space direction="vertical" size="large">
            {phase === "expired" ? <Text type="warning">{message}</Text> : null}
            {phase === "error" ? <Text type="danger">{message}</Text> : null}
            <Button
              type="primary"
              size="large"
              icon={<QrcodeOutlined />}
              onClick={startLogin}
            >
              生成登录二维码
            </Button>
          </Space>
        )}

        {(phase === "showing_qr" || phase === "scanned") && qrImage ? (
          <Space direction="vertical" size="large">
            <img
              src={`data:image/png;base64,${qrImage}`}
              alt="QR Code"
              style={{
                width: 240,
                height: 240,
                border: "1px solid #f0f0f0",
                borderRadius: 8,
              }}
            />
            <Text type={phase === "scanned" ? "success" : "secondary"}>
              {phase === "scanned"
                ? "已扫码，请在手机上确认"
                : "请使用 B 站 App 扫描二维码"}
            </Text>
            <Button icon={<ReloadOutlined />} onClick={startLogin}>
              刷新二维码
            </Button>
          </Space>
        ) : null}

        {phase === "success" ? (
          <Result
            status="success"
            icon={<CheckCircleOutlined />}
            title="登录成功"
            subTitle="正在加载账号信息..."
          />
        ) : null}
      </div>
    </Card>
  );
}

export default LoginPage;
