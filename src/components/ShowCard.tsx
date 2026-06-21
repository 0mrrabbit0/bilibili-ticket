import { Tag, Typography } from "antd";
import type { ProjectDetail } from "../pages/ShowDetail";

const { Text } = Typography;

interface Props {
  project: ProjectDetail;
  active?: boolean;
  onClick: () => void;
}

function flagColor(text: string) {
  if (text.includes("可售") || text.includes("预售")) return "success";
  if (text.includes("售罄") || text.includes("停售")) return "error";
  if (text.includes("未开售")) return "processing";
  if (text.includes("结束")) return "default";
  return "blue";
}

function formatPrice(low?: number | null, high?: number | null): string {
  if (!low && !high) return "";
  const lo = low ? (low / 100).toFixed(0) : "?";
  const hi = high ? (high / 100).toFixed(0) : "?";
  return lo === hi ? `¥${lo}` : `¥${lo}-${hi}`;
}

function ShowCard({ project, active = false, onClick }: Props) {
  const status = project.sale_flag || project.screens[0]?.sale_flag || "待查询";
  const priceText = formatPrice(project.price_low, project.price_high);

  return (
    <div
      onClick={onClick}
      style={{
        padding: "10px 14px",
        borderRadius: 8,
        border: active ? "2px solid #FB7299" : "1px solid #f0f0f0",
        background: active ? "rgba(251,114,153,0.04)" : "#fff",
        cursor: "pointer",
        transition: "all 0.15s",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 8,
        }}
      >
        <Text strong ellipsis style={{ flex: 1, fontSize: 14 }}>
          {project.name}
        </Text>
        <Tag color={flagColor(status)} style={{ flexShrink: 0, margin: 0, borderRadius: 999 }}>
          {status}
        </Tag>
      </div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          marginTop: 4,
          fontSize: 12,
          color: "#999",
          gap: 8,
        }}
      >
        <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {project.city ? `${project.city} · ` : ""}
          {project.venue || "场馆待定"}
        </span>
        {priceText ? (
          <span style={{ color: "#FB7299", fontWeight: 500, flexShrink: 0 }}>{priceText}</span>
        ) : null}
      </div>
    </div>
  );
}

export default ShowCard;
