import { Flame, Gauge, Wind } from "lucide-react";
import type { DetectionsLatestResponse, TelemetryLatest } from "../types/api";

interface SensorCardsProps {
  telemetry: TelemetryLatest | null;
  detections: DetectionsLatestResponse | null;
}

export function SensorCards({ telemetry, detections }: SensorCardsProps) {
  const stale = telemetry?.stale ?? true;
  const calibrated = telemetry?.calibrated ?? false;
  const anomaly = telemetry?.anomaly ?? false;

  const freshnessLabel = !telemetry?.host_timestamp
    ? "No Data"
    : stale
      ? "Stale (>5s)"
      : "Live";

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>MQ-2 Raw ADC</span>
          <Gauge className="h-3.5 w-3.5 text-slate-400" />
        </div>
        <div
          className={`mt-1 font-mono text-xl font-semibold ${
            stale
              ? "text-slate-500"
              : anomaly
                ? "text-red-400"
                : "text-slate-100"
          }`}
        >
          {telemetry?.mq2_raw != null && !stale ? telemetry.mq2_raw : "—"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {stale
            ? "Unavailable / stale"
            : `Avg: ${telemetry?.rolling_avg?.toFixed(1) ?? "—"} (12-bit)`}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
        <div className="text-xs text-slate-400">MQ-2 Baseline</div>
        <div
          className={`mt-1 font-mono text-xl font-semibold ${
            calibrated ? "text-emerald-300" : "text-amber-300"
          }`}
        >
          {calibrated && telemetry?.baseline != null
            ? telemetry.baseline.toFixed(1)
            : "Uncalibrated"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {calibrated ? "Clean-air ADC ref" : "Establish baseline"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
        <div className="text-xs text-slate-400">Anomaly Threshold</div>
        <div className="mt-1 font-mono text-xl font-semibold text-slate-100">
          +{telemetry?.threshold ?? "—"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          ADC delta (unvalidated)
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>Fire Confidence</span>
          <Flame className="h-3.5 w-3.5 text-orange-400" />
        </div>
        <div className="mt-1 font-mono text-xl font-semibold text-slate-100">
          {detections?.model_available
            ? `${(detections.fire_confidence * 100).toFixed(1)}%`
            : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {detections?.model_available ? "YOLO visual fire" : "Model not loaded"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>Smoke Confidence</span>
          <Wind className="h-3.5 w-3.5 text-cyan-400" />
        </div>
        <div className="mt-1 font-mono text-xl font-semibold text-slate-100">
          {detections?.model_available
            ? `${(detections.smoke_confidence * 100).toFixed(1)}%`
            : "N/A"}
        </div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {detections?.model_available ? "YOLO visual smoke" : "Model not loaded"}
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
        <div className="text-xs text-slate-400">Data Freshness</div>
        <div
          className={`mt-1 text-xl font-semibold ${
            freshnessLabel === "Live"
              ? "text-emerald-300"
              : freshnessLabel === "Stale (>5s)"
                ? "text-amber-300"
                : "text-slate-500"
          }`}
        >
          {freshnessLabel}
        </div>
        <div className="mt-0.5 truncate font-mono text-[11px] text-slate-400">
          {telemetry?.host_timestamp
            ? new Date(telemetry.host_timestamp).toLocaleTimeString()
            : "—"}
        </div>
      </div>
    </div>
  );
}
