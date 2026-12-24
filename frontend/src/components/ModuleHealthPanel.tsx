import { AlertTriangle, CheckCircle2, Cpu, HardDrive, XCircle } from "lucide-react";
import type { ConfigSchema, HealthResponse, SystemStatusResponse, TelemetryLatest } from "../types/api";

interface ModuleHealthPanelProps {
  backendReachable: boolean;
  health: HealthResponse | null;
  systemStatus: SystemStatusResponse | null;
  telemetry: TelemetryLatest | null;
  config: ConfigSchema | null;
}

type ChipStatus = "ONLINE" | "CONNECTED" | "ACTIVE" | "READY" | "NOT LOADED" | "OFFLINE" | "DISCONNECTED";

function StatusBadge({ status }: { status: ChipStatus }) {
  const isGood =
    status === "ONLINE" || status === "CONNECTED" || status === "ACTIVE" || status === "READY";
  const isWarn = status === "NOT LOADED";

  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-semibold ${
        isGood
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          : isWarn
            ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
            : "border-red-500/30 bg-red-500/10 text-red-300"
      }`}
    >
      {isGood ? (
        <CheckCircle2 className="h-3 w-3" />
      ) : isWarn ? (
        <AlertTriangle className="h-3 w-3" />
      ) : (
        <XCircle className="h-3 w-3" />
      )}
      {status}
    </span>
  );
}

export function ModuleHealthPanel({
  backendReachable,
  health,
  systemStatus,
  telemetry,
  config,
}: ModuleHealthPanelProps) {
  const port = config?.serial_port ?? "COM9";
  const baud = config?.serial_baudrate ?? 921600;
  const camOk = Boolean(backendReachable && health?.camera_available);
  const serialOk = Boolean(backendReachable && health?.serial_connected);
  const gasOk = Boolean(backendReachable && telemetry && !telemetry.stale && telemetry.mq2_raw != null);
  const dhtOk = Boolean(backendReachable && telemetry && !telemetry.stale && telemetry.dht_valid && !telemetry.dht_stale);
  const modelOk = Boolean(backendReachable && health?.model_available);

  const modules: { name: string; detail: string; status: ChipStatus }[] = [
    {
      name: "Camera Module",
      detail: "ESP32-CAM · GC2145 (160×120)",
      status: camOk ? "ONLINE" : "OFFLINE",
    },
    {
      name: "Gas Sensor Module",
      detail: "MQ-135 Analog · GPIO14 (ADC2_CH6)",
      status: gasOk ? "ONLINE" : "OFFLINE",
    },
    {
      name: "Temp / Humidity Module",
      detail: "DHT11 Digital · GPIO13",
      status: dhtOk ? "ONLINE" : "OFFLINE",
    },
    {
      name: "Serial / UART Link",
      detail: `${port} @ ${baud} bps (8N1)`,
      status: serialOk ? "CONNECTED" : "DISCONNECTED",
    },
    {
      name: "Backend Service",
      detail: "FastAPI + Uvicorn Worker",
      status: backendReachable ? "ACTIVE" : "OFFLINE",
    },
    {
      name: "Vision Model Service",
      detail: health?.model_status ?? "models/fire_smoke.pt",
      status: modelOk ? "READY" : "NOT LOADED",
    },
    {
      name: "Event Logging",
      detail: "SQLite + Snapshot Archive",
      status: backendReachable ? "ACTIVE" : "OFFLINE",
    },
  ];

  const details = [
    { label: "COM Port", value: port },
    { label: "Baud Rate", value: `${baud} bps` },
    { label: "Camera Resolution", value: "160 × 120 (GC2145)" },
    {
      label: "Model Status",
      value: modelOk ? "fire_smoke.pt (Loaded)" : "Model Not Loaded",
    },
    {
      label: "MQ-135 Baseline",
      value:
        telemetry?.calibrated && telemetry.baseline != null
          ? `${telemetry.baseline.toFixed(1)} ADC`
          : "Uncalibrated",
    },
    {
      label: "Device Health",
      value: backendReachable ? (systemStatus?.device_health ?? "N/A") : "OFFLINE",
    },
    {
      label: "Commanded LED (Unverified)",
      value: backendReachable
        ? (systemStatus?.commanded_led_state ?? "NONE")
        : "N/A",
    },
    {
      label: "Laptop Speaker Alarm",
      value: !backendReachable
        ? "N/A"
        : systemStatus?.alarm_muted
          ? "Muted"
          : systemStatus?.alarm_simulation_suppressed
            ? "Disabled (Simulation)"
            : systemStatus?.alarm_audible_active
              ? "Sounding"
              : systemStatus?.alarm_enabled
                ? "Standby"
                : "Disabled",
    },
  ];

  return (
    <div className="space-y-4">
      <section className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <Cpu className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">
            Device Health &amp; Module Status
          </h2>
        </div>

        <div className="space-y-2">
          {modules.map((item) => (
            <div
              key={item.name}
              className="flex items-center justify-between gap-2 rounded-md border border-slate-800/80 bg-[#090f1d] px-3 py-2 text-xs"
            >
              <div className="min-w-0">
                <div className="font-medium text-slate-100">{item.name}</div>
                <div className="truncate text-[11px] text-slate-400">{item.detail}</div>
              </div>
              <StatusBadge status={item.status} />
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <HardDrive className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-slate-100">
            System Configuration Details
          </h2>
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs">
          {details.map((d) => (
            <div
              key={d.label}
              className="rounded-md border border-slate-800/80 bg-[#090f1d] px-3 py-2"
            >
              <div className="text-[11px] text-slate-400">{d.label}</div>
              <div className="mt-0.5 truncate font-mono font-medium text-slate-100">
                {d.value}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
