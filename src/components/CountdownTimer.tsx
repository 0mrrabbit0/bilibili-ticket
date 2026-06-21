import { Typography } from "antd";

const { Text } = Typography;

interface Props {
  targetTime?: string | null;
  remainingSeconds?: number | null;
}

function formatCountdown(remainingSeconds: number) {
  const safe = Math.max(remainingSeconds, 0);
  const totalMilliseconds = Math.floor(safe * 1000);
  const days = Math.floor(totalMilliseconds / 86_400_000);
  const hours = Math.floor((totalMilliseconds % 86_400_000) / 3_600_000);
  const minutes = Math.floor((totalMilliseconds % 3_600_000) / 60_000);
  const seconds = Math.floor((totalMilliseconds % 60_000) / 1000);
  const milliseconds = totalMilliseconds % 1000;
  return `${days.toString().padStart(2, "0")}:${hours
    .toString()
    .padStart(2, "0")}:${minutes.toString().padStart(2, "0")}:${seconds
    .toString()
    .padStart(2, "0")}.${milliseconds.toString().padStart(3, "0")}`;
}

function CountdownTimer({ targetTime, remainingSeconds }: Props) {
  const value = formatCountdown(remainingSeconds ?? 0);
  const urgent = (remainingSeconds ?? 0) <= 10;

  return (
    <div
      style={{
        padding: 20,
        borderRadius: 16,
        background: urgent
          ? "linear-gradient(135deg, #fff1f0 0%, #fff7e6 100%)"
          : "linear-gradient(135deg, #f0f5ff 0%, #f6ffed 100%)",
        border: `1px solid ${urgent ? "#ffccc7" : "#d9f7be"}`,
      }}
    >
      <Text type="secondary">目标时间：{targetTime ?? "未设置"}</Text>
      <div
        style={{
          fontFamily: '"SFMono-Regular", "Consolas", monospace',
          fontSize: 32,
          lineHeight: 1.2,
          marginTop: 8,
          color: urgent ? "#cf1322" : "#1677ff",
          fontWeight: 700,
        }}
      >
        {value}
      </div>
    </div>
  );
}

export default CountdownTimer;
