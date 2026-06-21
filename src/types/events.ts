export type EventType =
  | "engine_status"
  | "log_line"
  | "countdown_tick"
  | "grab_result"
  | "login_status"
  | "order_update";

export interface EventMessage<TData = Record<string, unknown>> {
  type: EventType;
  data: TData;
  timestamp?: string | null;
}

export interface EngineStatusEvent {
  status: "online" | "offline" | "starting";
  version: string;
}

export interface LogLineEvent {
  level: "debug" | "info" | "warning" | "error";
  message: string;
  source: string;
}

export interface CountdownTickEvent {
  target_time: string;
  remaining_seconds: number;
  remaining_display: string;
}

export interface GrabResultEvent {
  success: boolean;
  attempt: number;
  order_id?: string | null;
  pay_url?: string | null;
  error_code?: number | null;
  error_message?: string | null;
  latency_ms?: number | null;
}

export interface LoginStatusEvent {
  status: "pending" | "scanned" | "confirmed" | "expired" | "error";
  message?: string;
  qr_url?: string | null;
}

export interface OrderUpdateEvent {
  order_id: string;
  status: string;
  pay_url?: string | null;
  remaining_seconds?: number | null;
}
