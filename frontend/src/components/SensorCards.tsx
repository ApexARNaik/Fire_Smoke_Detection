import {
  Activity,
  Camera,
  Clock,
  Flame,
  Gauge,
  Thermometer,
  Timer,
  Wind,
} from "lucide-react";
import type { DetectionState } from "../types/api";

export interface KpiMetrics {
  systemState: DetectionState;
  fireConfidence: number;
  smokeConfidence: number;
  mq2Raw: number;
  mq2Baseline: number;
  temperatureC: number;
  alertLatencyMs: number;
  cameraFps: number;
  uptimeFormatted: string;
}

interface SensorCardsProps {
  metrics: KpiMetrics;
}

export function SensorCards({ metrics }: SensorCardsProps) {
  const stateColor =
    metrics.systemState === "ALARM"
      ? "text-red-400"
      : metrics.systemState === "SUSPECT"
        ? "text-amber-300"
        : metrics.systemState === "NORMAL"
          ? "text-emerald-400"
          : "text-slate-300";

  const delta = metrics.mq2Raw - metrics.mq2Baseline;

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>System State</span>
          <Activity className="h-3.5 w-3.5 text-slate-400" />
        </div>
        <div className={`mt-1.5 text-xl font-bold tracking-tight ${stateColor}`}>
          {metrics.systemState}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">Fusion Engine</div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Fire Conf</span>
          <Flame className="h-3.5 w-3.5 text-orange-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-orange-300">
          {metrics.fireConfidence.toFixed(1)}%
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">YOLOv8 Vision</div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Smoke Conf</span>
          <Wind className="h-3.5 w-3.5 text-sky-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-sky-300">
          {metrics.smokeConfidence.toFixed(1)}%
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">Plume Classifier</div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>MQ-2 Gas</span>
          <Gauge className="h-3.5 w-3.5 text-amber-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {metrics.mq2Raw}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {delta >= 0 ? `+${delta}` : delta} vs {metrics.mq2Baseline.toFixed(0)} ADC
        </div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Temperature</span>
          <Thermometer className="h-3.5 w-3.5 text-rose-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-rose-300">
          {metrics.temperatureC.toFixed(1)}°C
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">Thermal Trend</div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Alert Latency</span>
          <Timer className="h-3.5 w-3.5 text-emerald-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {metrics.alertLatencyMs.toFixed(0)} ms
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">End-to-End</div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Camera FPS</span>
          <Camera className="h-3.5 w-3.5 text-cyan-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {metrics.cameraFps.toFixed(1)}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">160×120 UART</div>
      </div>

      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
          <span>Uptime</span>
          <Clock className="h-3.5 w-3.5 text-indigo-400" />
        </div>
        <div className="mt-1.5 font-mono text-xl font-bold text-slate-100">
          {metrics.uptimeFormatted}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">Session Active</div>
      </div>
    </div>
  );
}
