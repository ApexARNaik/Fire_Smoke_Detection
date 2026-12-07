import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import type {
  ConfigSchema,
  DetectionsLatestResponse,
  EventsResponse,
  HealthResponse,
  SerialPortInfo,
  SystemStatusResponse,
  TelemetryHistoryResponse,
  TelemetryLatest,
} from "../types/api";

export interface DashboardData {
  health: HealthResponse | null;
  telemetry: TelemetryLatest | null;
  history: TelemetryHistoryResponse | null;
  detections: DetectionsLatestResponse | null;
  systemStatus: SystemStatusResponse | null;
  events: EventsResponse | null;
  ports: SerialPortInfo[];
  config: ConfigSchema | null;
  backendReachable: boolean;
  lastError: string | null;
  refreshPorts: () => Promise<void>;
  refreshEvents: () => Promise<void>;
  refreshConfig: () => Promise<void>;
  refreshAll: () => Promise<void>;
}

export function useDashboardPolling(intervalMs = 750): DashboardData {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetryLatest | null>(null);
  const [history, setHistory] = useState<TelemetryHistoryResponse | null>(null);
  const [detections, setDetections] = useState<DetectionsLatestResponse | null>(null);
  const [systemStatus, setSystemStatus] = useState<SystemStatusResponse | null>(null);
  const [events, setEvents] = useState<EventsResponse | null>(null);
  const [ports, setPorts] = useState<SerialPortInfo[]>([]);
  const [config, setConfig] = useState<ConfigSchema | null>(null);
  const [backendReachable, setBackendReachable] = useState(false);
  const [lastError, setLastError] = useState<string | null>(null);

  const refreshPorts = useCallback(async () => {
    try {
      const p = await api.getPorts();
      setPorts(p);
    } catch {
      // ignore transient error
    }
  }, []);

  const refreshEvents = useCallback(async () => {
    try {
      const ev = await api.getEvents(25, 0);
      setEvents(ev);
    } catch {
      // ignore transient error
    }
  }, []);

  const refreshConfig = useCallback(async () => {
    try {
      const cfg = await api.getConfig();
      setConfig(cfg);
    } catch {
      // ignore transient error
    }
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      const [h, tel, hist, det, sys] = await Promise.all([
        api.getHealth(),
        api.getTelemetryLatest(),
        api.getTelemetryHistory(),
        api.getDetectionsLatest(),
        api.getSystemStatus(),
      ]);
      setHealth(h);
      setTelemetry(tel);
      setHistory(hist);
      setDetections(det);
      setSystemStatus(sys);
      setBackendReachable(true);
      setLastError(null);
    } catch (err) {
      setBackendReachable(false);
      setLastError(err instanceof Error ? err.message : "Backend unreachable");
    }
  }, []);

  useEffect(() => {
    refreshAll();
    refreshPorts();
    refreshEvents();
    refreshConfig();

    const fastTimer = setInterval(refreshAll, intervalMs);
    const slowTimer = setInterval(refreshEvents, 3000);
    return () => {
      clearInterval(fastTimer);
      clearInterval(slowTimer);
    };
  }, [intervalMs, refreshAll, refreshPorts, refreshEvents, refreshConfig]);

  return {
    health,
    telemetry,
    history,
    detections,
    systemStatus,
    events,
    ports,
    config,
    backendReachable,
    lastError,
    refreshPorts,
    refreshEvents,
    refreshConfig,
    refreshAll,
  };
}
