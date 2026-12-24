import {
  Activity,
  AlertTriangle,
  Camera,
  Droplets,
  Flame,
  Gauge,
  Thermometer,
  Timer,
} from "lucide-react";
import type { DetectionState } from "../types/api";

export interface KpiMetrics {
  backendReachable: boolean;
  cameraAvailable: boolean;
  modelAvailable: boolean;
  systemState: DetectionState;
  fireConfidence: number | null;
  mq2Raw: number | null;
  mq2RollingAvg: number | null;
  mq2Baseline: number | null;
  mq2Threshold: number | null;
  mq2Calibrated: boolean;
  mq2Anomaly: boolean;
  mq2Stale: boolean;
  gasSaturated: boolean;
  temperatureC: number | null;
  humidityPct: number | null;
  dhtValid: boolean;
  dhtStale: boolean;
  tempRateOfRise: number | null;
  tempAnomaly: boolean;
  alertLatencyMs: number | null;
  cameraFps: number | null;
}

interface SensorCardsProps {
  metrics: KpiMetrics;
}

export function SensorCards({ metrics }: SensorCardsProps) {
  const stateColor = !metrics.backendReachable
    ? "text-slate-400"
    : metrics.systemState === "ALARM"
      ? "text-red-400"
      : metrics.systemState === "SUSPECT"
        ? "text-amber-300"
        : metrics.systemState === "NORMAL"
          ? "text-emerald-400"
          : "text-slate-300";

  const gasValid =
    metrics.backendReachable && !metrics.mq2Stale && metrics.mq2Raw != null;

  const gasStatusText = !gasValid
    ? "N/A"
    : metrics.gasSaturated
      ? "Saturated"
      : !metrics.mq2Calibrated
        ? "Uncalibrated"
        : metrics.mq2Anomaly
          ? "Anomaly"
          : "Normal";

  const gasStatusColor = !gasValid
    ? "text-slate-400"
    : metrics.gasSaturated || metrics.mq2Anomaly
      ? "text-red-400"
      : !metrics.mq2Calibrated
        ? "text-amber-300"
        : "text-emerald-400";

  const dhtOk = metrics.backendReachable && !metrics.mq2Stale && metrics.dhtValid && !metrics.dhtStale;

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>System State</span>
          <Activity className="h-3.5 w-3.5 text-slate-400" />
        </div>
        <div className={`mt-1.5 text-xl font-bold tracking-tight ${stateColor}`}>
          {metrics.backendReachable ? metrics.systemState : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {metrics.backendReachable ? "3-Modality Fusion" : "Backend Offline"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Fire Conf</span>
          <Flame className="h-3.5 w-3.5 text-orange-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-orange-300">
          {!metrics.backendReachable || !metrics.cameraAvailable
            ? "N/A"
            : !metrics.modelAvailable
              ? "—"
              : metrics.fireConfidence != null
                ? `${metrics.fireConfidence.toFixed(1)}%`
                : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {!metrics.modelAvailable ? "Model Not Loaded" : "Fire-Only YOLO"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>MQ-135 Gas</span>
          <Gauge className="h-3.5 w-3.5 text-amber-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {gasValid ? metrics.mq2Raw : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {gasValid
            ? `Avg ${metrics.mq2RollingAvg?.toFixed(1) ?? "N/A"}`
            : "Sensor Unavailable"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>MQ-135 Status</span>
          <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
        </div>
        <div className={`mt-1.5 text-lg font-bold ${gasStatusColor}`}>
          {gasStatusText}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {metrics.mq2Calibrated && metrics.mq2Baseline != null
            ? `Base ${metrics.mq2Baseline.toFixed(0)} (+${metrics.mq2Threshold ?? 0})`
            : "Baseline Required"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Temperature</span>
          <Thermometer
            className={`h-3.5 w-3.5 ${
              dhtOk && metrics.tempAnomaly ? "text-red-400" : "text-rose-400"
            }`}
          />
        </div>
        <div
          className={`mt-1.5 font-mono text-xl font-bold ${
            !dhtOk
              ? "text-slate-400"
              : metrics.tempAnomaly
                ? "text-red-400"
                : "text-rose-300"
          }`}
        >
          {dhtOk && metrics.temperatureC != null
            ? `${metrics.temperatureC.toFixed(1)}°C`
            : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {!dhtOk
            ? "DHT11 Invalid/Stale"
            : metrics.tempRateOfRise != null
              ? `RoR: ${metrics.tempRateOfRise >= 0 ? "+" : ""}${metrics.tempRateOfRise.toFixed(1)}°C/m`
              : "DHT11 Live"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Humidity</span>
          <Droplets className="h-3.5 w-3.5 text-sky-400" />
        </div>
        <div
          className={`mt-1.5 font-mono text-xl font-bold ${
            dhtOk ? "text-sky-300" : "text-slate-400"
          }`}
        >
          {dhtOk && metrics.humidityPct != null
            ? `${metrics.humidityPct.toFixed(1)}%`
            : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {dhtOk ? "DHT11 Relative" : "DHT11 Unavailable"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Latency</span>
          <Timer className="h-3.5 w-3.5 text-emerald-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {metrics.backendReachable &&
          metrics.modelAvailable &&
          metrics.alertLatencyMs != null
            ? `${metrics.alertLatencyMs.toFixed(0)} ms`
            : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {metrics.modelAvailable ? "Inference Time" : "Model Not Loaded"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Camera FPS</span>
          <Camera className="h-3.5 w-3.5 text-cyan-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {metrics.backendReachable &&
          metrics.cameraAvailable &&
          metrics.cameraFps != null
            ? metrics.cameraFps.toFixed(2)
            : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {metrics.cameraAvailable ? "160×120 UART" : "Camera Offline"}
        </div>
      </div>
    </div>
  );
}
