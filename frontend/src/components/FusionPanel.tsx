import { AlertOctagon, CheckCircle2, Flame, Gauge, ShieldCheck, Thermometer, Wrench } from "lucide-react";
import type { DetectionState } from "../types/api";

interface FusionPanelProps {
  state: DetectionState;
  modelAvailable?: boolean;
  fireConfidence: number | null;
  mq2Raw: number | null;
  mq2ThresholdLine: number | null;
  mq2Calibrated?: boolean;
  mq2Stale?: boolean;
  temperatureC?: number | null;
  humidityPct?: number | null;
  tempRateOfRise?: number | null;
  dhtValid?: boolean;
  dhtStale?: boolean;
  reason: string;
}

export function FusionPanel({
  state,
  modelAvailable = true,
  fireConfidence,
  mq2Raw,
  mq2ThresholdLine,
  mq2Calibrated = true,
  mq2Stale = false,
  temperatureC = null,
  humidityPct = null,
  tempRateOfRise = null,
  dhtValid = true,
  dhtStale = false,
  reason,
}: FusionPanelProps) {
  const isAlarm = state === "ALARM";
  const isNormal = state === "NORMAL";
  const isFault = state === "FAULT";

  const gasValid = !mq2Stale && mq2Raw != null;
  const dhtOk = !mq2Stale && dhtValid && !dhtStale && temperatureC != null;

  return (
    <section
      className={`rounded-lg border p-4 shadow-sm ${
        isAlarm
          ? "border-red-500/50 bg-red-950/20"
          : isNormal
            ? "border-emerald-500/40 bg-emerald-950/15"
            : isFault
              ? "border-slate-600/50 bg-slate-900/70"
              : "border-amber-500/40 bg-amber-950/15"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          {isAlarm ? (
            <AlertOctagon className="h-6 w-6 text-red-400" />
          ) : isFault ? (
            <Wrench className="h-6 w-6 text-slate-400" />
          ) : (
            <CheckCircle2 className="h-6 w-6 text-emerald-400" />
          )}
          <div>
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Sensor Fusion Decision Engine
            </div>
            <div
              className={`text-xl font-bold tracking-tight ${
                isAlarm
                  ? "text-red-300"
                  : isNormal
                    ? "text-emerald-300"
                    : isFault
                      ? "text-slate-200"
                      : "text-amber-300"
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
              : isNormal
                ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-200"
                : isFault
                  ? "border-slate-600 bg-slate-800 text-slate-300"
                  : "border-amber-500/40 bg-amber-500/15 text-amber-200"
          }`}
        >
          {isAlarm
            ? "Fire Alarm Active"
            : isNormal
              ? "Channels Nominal"
              : isFault
                ? "Attention Required"
                : "Suspicious Activity"}
        </span>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <Flame className="h-3.5 w-3.5 text-orange-400" />
            Visual Fire Detection
          </div>
          <div className="mt-1 font-medium text-slate-100">
            {!modelAvailable
              ? "Model Not Loaded"
              : fireConfidence != null
                ? `Fire ${fireConfidence.toFixed(1)}%`
                : "N/A"}
          </div>
        </div>

        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <Gauge className="h-3.5 w-3.5 text-amber-400" />
            MQ-135 Gas Status
          </div>
          <div className="mt-1 font-medium text-slate-100">
            {!gasValid
              ? "N/A (Unavailable)"
              : `${mq2Raw} ADC (${
                  !mq2Calibrated || mq2ThresholdLine == null
                    ? "Uncalibrated"
                    : mq2Raw >= mq2ThresholdLine
                      ? "Above Threshold"
                      : "Within Baseline"
                })`}
          </div>
        </div>

        <div className="rounded-md border border-slate-800 bg-[#090f1d] p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400">
            <Thermometer className="h-3.5 w-3.5 text-rose-400" />
            DHT11 Temp &amp; Humidity
          </div>
          <div className="mt-1 font-medium text-slate-100">
            {dhtOk
              ? `${temperatureC!.toFixed(1)}°C · ${humidityPct != null ? `${humidityPct.toFixed(0)}%` : "—"}` +
                (tempRateOfRise != null ? ` (${tempRateOfRise >= 0 ? "+" : ""}${tempRateOfRise.toFixed(1)}°C/m)` : "")
              : "Invalid / Stale"}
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
