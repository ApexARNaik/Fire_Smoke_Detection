import type {
  ActionResponse,
  CalibrationResponse,
  ConfigSchema,
  DetectionsLatestResponse,
  EventsResponse,
  HealthResponse,
  SerialPortInfo,
  SystemStatusResponse,
  TelemetryHistoryResponse,
  TelemetryLatest,
} from "../types/api";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/api/health"),
  getPorts: () => requestJson<SerialPortInfo[]>("/api/serial/ports"),
  connectDevice: (port: string, baudrate: number) =>
    requestJson<ActionResponse>("/api/device/connect", {
      method: "POST",
      body: JSON.stringify({ port, baudrate }),
    }),
  disconnectDevice: () =>
    requestJson<ActionResponse>("/api/device/disconnect", { method: "POST" }),
  getTelemetryLatest: () => requestJson<TelemetryLatest>("/api/telemetry/latest"),
  getTelemetryHistory: () => requestJson<TelemetryHistoryResponse>("/api/telemetry/history"),
  getDetectionsLatest: () => requestJson<DetectionsLatestResponse>("/api/detections/latest"),
  getSystemStatus: () => requestJson<SystemStatusResponse>("/api/system/status"),
  getEvents: (limit = 25, offset = 0) =>
    requestJson<EventsResponse>(`/api/events?limit=${limit}&offset=${offset}`),
  calibrateBaseline: () =>
    requestJson<CalibrationResponse>("/api/calibration/baseline", { method: "POST" }),
  resetBaseline: () =>
    requestJson<CalibrationResponse>("/api/calibration/reset", { method: "POST" }),
  getConfig: () => requestJson<ConfigSchema>("/api/config"),
  updateConfig: (patch: Partial<ConfigSchema>) =>
    requestJson<ConfigSchema>("/api/config", {
      method: "PUT",
      body: JSON.stringify(patch),
    }),
  setAlarmMute: (muted: boolean) =>
    requestJson<ActionResponse>("/api/alarm/mute", {
      method: "POST",
      body: JSON.stringify({ muted }),
    }),
  testAlarm: () =>
    requestJson<ActionResponse>("/api/alarm/test", { method: "POST" }),
  acknowledgeAlarm: () =>
    requestJson<ActionResponse>("/api/alarm/acknowledge", { method: "POST" }),
};
