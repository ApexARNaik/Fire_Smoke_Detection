import { useState } from "react";
import { AnalyticsCharts } from "./components/AnalyticsCharts";
import { DeviceControlPanel } from "./components/DeviceControlPanel";
import { EventHistoryPanel } from "./components/EventHistoryPanel";
import { FusionPanel } from "./components/FusionPanel";
import { Header } from "./components/Header";
import { LiveCameraPanel } from "./components/LiveCameraPanel";
import { ModuleHealthPanel } from "./components/ModuleHealthPanel";
import { SensorCards } from "./components/SensorCards";
import { useDashboardPolling } from "./hooks/useDashboardPolling";
import { PresentationDashboard } from "./pages/PresentationDashboard";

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
    history,
    detections,
    systemStatus,
    events,
    ports,
    config,
    backendReachable,
    lastError,
    refreshPorts,
    refreshConfig,
    refreshAll,
  } = useDashboardPolling(750);

  const navigate = (target: "main" | "presentation") => {
    setRoute(target);
    const nextUrl = target === "presentation" ? "/presentation" : "/";
    window.history.pushState({}, "", nextUrl);
  };

  if (route === "presentation") {
    return <PresentationDashboard onNavigateMain={() => navigate("main")} />;
  }

  const serialConnected = Boolean(backendReachable && health?.serial_connected);
  const simulationActive = Boolean(backendReachable && health?.simulation_active);
  const cameraAvailable = Boolean(backendReachable && health?.camera_available);
  const modelAvailable = Boolean(backendReachable && detections?.model_available);

  const systemState = backendReachable
    ? (systemStatus?.detection_state ?? "FAULT")
    : "FAULT";

  const fireConfidence =
    backendReachable && cameraAvailable && modelAvailable
      ? detections!.fire_confidence * 100
      : null;

  const mq2Stale = !backendReachable || (telemetry?.stale ?? true);
  const mq2Raw = !mq2Stale ? (telemetry?.mq2_raw ?? null) : null;
  const mq2RollingAvg = !mq2Stale ? (telemetry?.rolling_avg ?? null) : null;
  const mq2Baseline = backendReachable ? (telemetry?.baseline ?? null) : null;
  const mq2Threshold = backendReachable ? (telemetry?.threshold ?? null) : null;
  const mq2Calibrated = Boolean(backendReachable && telemetry?.calibrated);
  const mq2Anomaly = Boolean(!mq2Stale && telemetry?.anomaly);
  const mq2ThresholdLine =
    mq2Baseline != null && mq2Threshold != null
      ? mq2Baseline + mq2Threshold
      : null;

  const handleActionDone = async () => {
    await Promise.all([refreshAll(), refreshConfig()]);
  };

  return (
    <div className="min-h-screen bg-[#060b16] text-slate-100">
      <Header
        connected={serialConnected}
        simulationActive={simulationActive}
        backendReachable={backendReachable}
        serialPort={config?.serial_port ?? "COM9"}
        detectionState={systemState}
        activeRoute={route}
        onNavigate={navigate}
      />

      <main className="mx-auto max-w-[1440px] space-y-4 p-4 sm:p-5">
        {!backendReachable && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
            Backend API unreachable ({lastError ?? "connection error"}). Start FastAPI on port 8000.
          </div>
        )}

        {/* Top 8 KPI Cards (Strictly Live Backend Data) */}
        <SensorCards
          metrics={{
            backendReachable,
            cameraAvailable,
            modelAvailable,
            systemState,
            fireConfidence,
            mq2Raw,
            mq2RollingAvg,
            mq2Baseline,
            mq2Threshold,
            mq2Calibrated,
            mq2Anomaly,
            mq2Stale,
            gasSaturated: Boolean(!mq2Stale && telemetry?.gas_saturated),
            temperatureC: telemetry?.temperature_c ?? null,
            humidityPct: telemetry?.humidity_pct ?? null,
            dhtValid: Boolean(telemetry?.dht_valid),
            dhtStale: Boolean(telemetry?.dht_stale ?? true),
            tempRateOfRise: telemetry?.temp_rate_of_rise ?? null,
            tempAnomaly: Boolean(telemetry?.temp_anomaly),
            alertLatencyMs: detections?.inference_latency_ms ?? null,
            cameraFps: systemStatus?.camera_fps ?? null,
          }}
        />

        {/* Central Monitoring Grid */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <LiveCameraPanel
              backendReachable={backendReachable}
              serialConnected={serialConnected}
              cameraAvailable={cameraAvailable}
              imageStale={Boolean(systemStatus?.image_stale ?? true)}
              frameId={!mq2Stale ? (telemetry?.frame_id ?? null) : null}
              frameAgeS={systemStatus?.frame_age_s ?? null}
              captureTimestamp={telemetry?.host_timestamp ?? null}
              fps={systemStatus?.camera_fps ?? null}
              captureIntervalS={systemStatus?.capture_interval_s ?? 1.0}
              inferenceLatencyMs={detections?.inference_latency_ms ?? null}
              modelAvailable={modelAvailable}
              modelStatusLabel={detections?.model_status ?? "Model Not Loaded"}
            />
            <AnalyticsCharts
              history={backendReachable ? history : null}
              modelAvailable={modelAvailable}
              fireConfidence={fireConfidence}
            />
          </div>

          <div className="space-y-4 lg:col-span-5">
            <FusionPanel
              state={systemState}
              modelAvailable={modelAvailable}
              fireConfidence={fireConfidence}
              mq2Raw={mq2Raw}
              mq2ThresholdLine={mq2ThresholdLine}
              mq2Calibrated={mq2Calibrated}
              mq2Stale={mq2Stale}
              temperatureC={telemetry?.temperature_c ?? null}
              humidityPct={telemetry?.humidity_pct ?? null}
              tempRateOfRise={telemetry?.temp_rate_of_rise ?? null}
              dhtValid={Boolean(telemetry?.dht_valid)}
              dhtStale={Boolean(telemetry?.dht_stale ?? true)}
              reason={
                backendReachable
                  ? (systemStatus?.state_reason ?? "Waiting for system status...")
                  : "Backend API unreachable."
              }
            />
            <ModuleHealthPanel
              backendReachable={backendReachable}
              health={health}
              systemStatus={systemStatus}
              telemetry={telemetry}
              config={config}
            />
          </div>
        </div>

        {/* Hardware & Calibration Controls (COM9 · 921600) */}
        <DeviceControlPanel
          ports={ports}
          connected={serialConnected}
          simulationActive={simulationActive}
          modelAvailable={modelAvailable}
          modelStatus={detections?.model_status ?? "Model Not Loaded"}
          calibrated={mq2Calibrated}
          config={config}
          systemStatus={systemStatus}
          onRefreshPorts={refreshPorts}
          onActionDone={handleActionDone}
        />

        {/* Actual Database Events */}
        <EventHistoryPanel
          items={events?.items ?? []}
          total={events?.total ?? 0}
        />
      </main>
    </div>
  );
}

export default App;
