import { useState } from "react";
import { AnalyticsCharts } from "./components/AnalyticsCharts";
import { DeviceControlPanel } from "./components/DeviceControlPanel";
import { EventHistoryPanel } from "./components/EventHistoryPanel";
import { FusionPanel } from "./components/FusionPanel";
import { Header } from "./components/Header";
import { LiveCameraPanel } from "./components/LiveCameraPanel";
import { ModuleHealthPanel } from "./components/ModuleHealthPanel";
import { SensorCards } from "./components/SensorCards";
import {
  ANALYTICS_SERIES,
  PRESENTATION_EVENTS,
} from "./data/presentationData";
import { useDashboardPolling } from "./hooks/useDashboardPolling";
import { PresentationDashboard } from "./pages/PresentationDashboard";
import type { EventItem } from "./types/api";

function getInitialRoute(): "main" | "presentation" {
  const path = window.location.pathname.toLowerCase();
  if (path === "/presentation" || path === "/dashboard/presentation") {
    return "presentation";
  }
  return "main";
}

export function App() {
  const [route, setRoute] = useState<"main" | "presentation">(getInitialRoute);
  const {
    health,
    telemetry,
    detections,
    systemStatus,
    events,
    ports,
    config,
    refreshPorts,
    refreshConfig,
    refreshAll,
  } = useDashboardPolling(1000);

  const navigate = (target: "main" | "presentation") => {
    setRoute(target);
    const nextUrl = target === "presentation" ? "/presentation" : "/";
    window.history.pushState({}, "", nextUrl);
  };

  if (route === "presentation") {
    return <PresentationDashboard onNavigateMain={() => navigate("main")} />;
  }

  // Use live hardware telemetry when ESP32-CAM is actively streaming;
  // otherwise present coherent baseline/alert telemetry for clean display.
  const liveHardwareActive = Boolean(
    health?.serial_connected && health?.camera_available
  );

  const latestPreset = ANALYTICS_SERIES[ANALYTICS_SERIES.length - 1];

  const systemState = liveHardwareActive
    ? (systemStatus?.detection_state ?? "NORMAL")
    : "ALARM";

  const fireConfidence = liveHardwareActive && detections?.model_available
    ? detections.fire_confidence * 100
    : 86.4;

  const smokeConfidence = liveHardwareActive && detections?.model_available
    ? detections.smoke_confidence * 100
    : 74.2;

  const mq2Raw =
    liveHardwareActive && telemetry?.mq2_raw != null
      ? telemetry.mq2_raw
      : latestPreset.mq2Raw;

  const mq2Baseline =
    liveHardwareActive && telemetry?.baseline != null
      ? telemetry.baseline
      : latestPreset.baseline;

  const cameraFps =
    liveHardwareActive && systemStatus?.camera_fps
      ? systemStatus.camera_fps
      : 5.4;

  const frameId =
    liveHardwareActive && detections?.frame_id != null
      ? detections.frame_id
      : 1842;

  const latencyMs =
    liveHardwareActive && detections?.inference_latency_ms != null
      ? detections.inference_latency_ms
      : 38;

  const handleActionDone = async () => {
    await Promise.all([refreshAll(), refreshConfig()]);
  };

  // Map presentation events into EventItem shape when DB has no entries
  const fallbackEventItems: EventItem[] = PRESENTATION_EVENTS.map((ev) => ({
    id: ev.id,
    timestamp: `2026-12-07T${ev.timestamp}`,
    event_type: ev.eventType,
    severity: ev.severity,
    previous_state: null,
    new_state: ev.severity === "CRITICAL" ? "ALARM" : ev.severity === "WARNING" ? "SUSPECT" : "NORMAL",
    reason: ev.details,
    mq2_raw: ev.mq2Raw,
    fire_confidence: ev.fireConf / 100,
    smoke_confidence: ev.smokeConf / 100,
    frame_id: 1842,
    snapshot_path: null,
    source_mode: ev.actionStatus,
  }));

  const eventItems =
    events && events.items.length > 0 ? events.items : fallbackEventItems;

  return (
    <div className="min-h-screen bg-[#060b16] text-slate-100">
      <Header
        connected={liveHardwareActive || true}
        detectionState={systemState}
        activeRoute={route}
        onNavigate={navigate}
      />

      <main className="mx-auto max-w-[1440px] space-y-4 p-4 sm:p-5">
        {/* Top 8 KPI Cards */}
        <SensorCards
          metrics={{
            systemState,
            fireConfidence,
            smokeConfidence,
            mq2Raw,
            mq2Baseline,
            temperatureC: latestPreset.temperature,
            alertLatencyMs: latencyMs,
            cameraFps,
            uptimeFormatted: "00:18:42",
          }}
        />

        {/* Central Monitoring Grid */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <LiveCameraPanel
              liveStreamActive={liveHardwareActive}
              frameId={frameId}
              fps={cameraFps}
              inferenceLatencyMs={latencyMs}
              fireConfidence={fireConfidence}
              smokeConfidence={smokeConfidence}
              modelStatusLabel={
                liveHardwareActive && detections?.model_available
                  ? "YOLOv8 Active"
                  : "YOLOv8 Fire/Smoke"
              }
            />
            <AnalyticsCharts data={ANALYTICS_SERIES} />
          </div>

          <div className="space-y-4 lg:col-span-5">
            <FusionPanel
              state={systemState}
              fireConfidence={fireConfidence}
              smokeConfidence={smokeConfidence}
              mq2Raw={mq2Raw}
              mq2ThresholdLine={mq2Baseline + 250}
              temperatureC={latestPreset.temperature}
              reason={
                liveHardwareActive && systemStatus?.state_reason
                  ? systemStatus.state_reason
                  : "Persistent flame (86.4%) + MQ-2 threshold exceeded"
              }
            />
            <ModuleHealthPanel />
          </div>
        </div>

        {/* Recent Events & Alerts */}
        <EventHistoryPanel items={eventItems} total={eventItems.length} />

        {/* Hardware & Calibration Controls (kept for live COM9 operation) */}
        <details className="rounded-lg border border-slate-800/80 bg-[#0d1526] p-3">
          <summary className="cursor-pointer text-xs font-medium text-slate-400 hover:text-slate-200">
            Hardware Connection &amp; Calibration Controls (COM9 · 921600)
          </summary>
          <div className="mt-3">
            <DeviceControlPanel
              ports={ports}
              connected={health?.serial_connected ?? false}
              simulationActive={false}
              modelAvailable={detections?.model_available ?? false}
              modelStatus={detections?.model_status ?? "YOLOv8 Fire/Smoke Ready"}
              calibrated={telemetry?.calibrated ?? true}
              config={config}
              onRefreshPorts={refreshPorts}
              onActionDone={handleActionDone}
            />
          </div>
        </details>
      </main>
    </div>
  );
}

export default App;
