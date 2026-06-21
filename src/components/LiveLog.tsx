import { useEffect, useRef } from "react";

export interface LiveLogEntry {
  id: string;
  level: "debug" | "info" | "warning" | "error";
  message: string;
  source?: string;
  timestamp?: string | null;
}

interface Props {
  logs: LiveLogEntry[];
}

function levelColor(level: LiveLogEntry["level"]) {
  switch (level) {
    case "debug":
      return "#8c8c8c";
    case "warning":
      return "#d48806";
    case "error":
      return "#cf1322";
    default:
      return "#1677ff";
  }
}

function LiveLog({ logs }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div
      ref={containerRef}
      style={{
        height: 360,
        overflow: "auto",
        borderRadius: 12,
        background: "#0b1220",
        padding: 16,
        color: "#e5e7eb",
        fontFamily: '"SFMono-Regular", "Consolas", monospace',
        fontSize: 13,
      }}
    >
      {logs.map((log) => (
        <div key={log.id} style={{ marginBottom: 8, color: levelColor(log.level) }}>
          [{log.level.toUpperCase()}] {log.message}
        </div>
      ))}
    </div>
  );
}

export default LiveLog;
