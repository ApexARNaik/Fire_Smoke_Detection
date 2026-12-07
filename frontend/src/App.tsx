import { DetectionStatePanel } from "./components/DetectionStatePanel";
import { DeviceControlPanel } from "./components/DeviceControlPanel";
import { EventHistoryPanel } from "./components/EventHistoryPanel";
import { GasSensorChart } from "./components/GasSensorChart";
import { Header } from "./components/Header";
import { LiveCameraPanel } from "./components/LiveCameraPanel";
import { SensorCards } from "./components/SensorCards";
import { SettingsPanel } from "./components/SettingsPanel";
import { useDashboardPolling } from "./hooks/useDashboardPolling";

export function App() {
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

  const simulationActive =
    systemStatus?.simulation_active ?? health?.simulation_active ?? false;
  const cameraAvailable = health?.camera_available ?? false;
  const serialConnected = health?.serial_connected ?? false;

  const handleActionDone = async () => {
    await Promise.all([refreshAll(), refreshConfig()]);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Header
        connected={serialConnected}
        cameraAvailable={cameraAvailable}
        simulationActive={simulationActive}
        detectionState={systemStatus?.detection_state ?? "FAULT"}
        backendReachable={backendReachable}
      />

      <main className="mx-auto max-w-7xl space-y-4 p-4">
        {!backendReachable && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
            Backend API is unreachable ({lastError ?? "connection error"}). Start FastAPI on port 8000.
          </div>
        )}

        <SensorCards telemetry={telemetry} detections={detections} />

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <LiveCameraPanel
              cameraAvailable={cameraAvailable}
              cameraFps={systemStatus?.camera_fps ?? 0}
              inferenceFps={systemStatus?.inference_fps ?? 0}
              detections={detections}
              simulationActive={simulationActive}
            />
            <GasSensorChart history={history} />
          </div>

          <div className="space-y-4 lg:col-span-5">
            <DetectionStatePanel status={systemStatus} />
            <DeviceControlPanel
              ports={ports}
              connected={serialConnected}
              simulationActive={simulationActive}
              modelAvailable={detections?.model_available ?? false}
              modelStatus={detections?.model_status ?? "Model Not Loaded"}
              calibrated={telemetry?.calibrated ?? false}
              config={config}
              onRefreshPorts={refreshPorts}
              onActionDone={handleActionDone}
            />
            <SettingsPanel config={config} onSaved={handleActionDone} />
          </div>
        </div>

        <EventHistoryPanel
          items={events?.items ?? []}
          total={events?.total ?? 0}
        />
      </main>
    </div>
  );
}

export default App;
