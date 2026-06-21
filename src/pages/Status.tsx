import { Badge, Card, Descriptions, Result, Typography } from "antd";
import { LoadingOutlined } from "@ant-design/icons";

interface Props {
  engineStatus: "connecting" | "online" | "offline";
  enginePort: number | null;
  statusHint: string;
}

function StatusPage({ engineStatus, enginePort, statusHint }: Props) {
  if (engineStatus === "connecting") {
    return (
      <Result
        icon={<LoadingOutlined style={{ color: "#00A1D6" }} />}
        title="正在连接抢票引擎..."
        subTitle={statusHint}
      />
    );
  }

  if (engineStatus === "offline") {
    return (
      <Result
        status="error"
        title="引擎连接失败"
        subTitle={statusHint}
      />
    );
  }

  return (
    <Card title="系统状态">
      <Descriptions column={1} bordered>
        <Descriptions.Item label="引擎状态">
          <Badge status="success" text="在线" />
        </Descriptions.Item>
        <Descriptions.Item label="引擎端口">{enginePort}</Descriptions.Item>
        <Descriptions.Item label="版本">v0.6.0</Descriptions.Item>
        <Descriptions.Item label="连接说明">
          <Typography.Text>{statusHint}</Typography.Text>
        </Descriptions.Item>
      </Descriptions>
    </Card>
  );
}

export default StatusPage;
