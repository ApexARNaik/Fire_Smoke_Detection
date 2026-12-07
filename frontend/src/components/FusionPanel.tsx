import { AlertOctagon, CheckCircle2, Flame, Gauge, ShieldCheck, Thermometer } from "lucide-react";
import type { DetectionState } from "../types/api";

interface FusionPanelProps {
  state: DetectionState;
  fireConfidence: number;
  smokeConfidence: number;
  mq2Raw: number;
  mq2ThresholdLine: number;
  temperatureC: number;
  reason: string;
}

export function FusionPanel({
  state,
  fireConfidence,
  smokeConfidence,
  mq2Raw,
  mq2ThresholdLine,
  temperatureC,
  reason,
}: FusionPanelProps) {
  const isAlarm = state === "ALARM";
  const isNormal = state === "NORMAL";

  return (
    <section
      className={`rounded-lg border p-4 shadow-sm ${
        isAlarm
          ? "border-red-500/50 bg-red-950/20"
          : isNormal
            ? "border-emerald-500/40 bg-emerald-950/15"
            : "border-amber-500/40 bg-amber-950/15"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          {isAlarm ? (
            <AlertOctagon className="h-6 w-6 text-red-400" />
          ) : (
            <CheckCircle2 className="h-6 w-6 text-emerald-400" />
          )}
          <div>
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Sensor Fusion Decision Engine
            </div>
            <div
              className={`text-xl font-bold tracking-tight ${
                isAlarm ? "text-red-300" : isNormal ? "text-emerald-300" : "text-amber-300"
              }`}
            >
              {state}
            </div>
          </div>
        </div>
        <span
          className={`rounded-md border px-2.5 py-1 text-xs font-semibold ${
            isAlarm
              ? "border-red-500/50 bg-red-500/20 text-red-200"
              : "border-emerald-500/40 bg-emerald-500/15 text-emerald-200"
          }`}
        >
          {isAlarm ? "Multi-Modal Corroborated" : "All Channels Nominal"}
        </span>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <Flame className="h-3.5 w-3.5 text-orange-400" />
            Visual Detection
          </div>
          <div className="mt-1 font-medium text-slate-100">
            Fire {fireConfidence.toFixed(1)}% · Smoke {smokeConfidence.toFixed(1)}%
          </div>
        </div>

        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <Gauge className="h-3.5 w-3.5 text-amber-400" />
            Gas Sensor Status
          </div>
          <div className="mt-1 font-medium text-slate-100">
            {mq2Raw} ADC ({mq2Raw >= mq2ThresholdLine ? "Above Threshold" : "Within Baseline"})
          </div>
        </div>

        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <Thermometer className="h-3.5 w-3.5 text-rose-400" />
            Temperature Trend
          </div>
          <div className="mt-1 font-medium text-slate-100">
            {temperatureC.toFixed(1)}°C ({temperatureC >= 35 ? "Rising Gradient" : "Stable"})
          </div>
        </div>

        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <ShieldCheck className="h-3.5 w-3.5 text-sky-400" />
            Decision Output
          </div>
          <div className="mt-1 font-medium text-slate-100">{reason}</div>
        </div>
      </div>
    </section>
  );
}
