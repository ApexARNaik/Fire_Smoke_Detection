import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TelemetryHistoryResponse } from "../types/api";

interface AnalyticsChartsProps {
  history: TelemetryHistoryResponse | null;
  modelAvailable: boolean;
  fireConfidence: number | null;
}

const tooltipStyle = {
  backgroundColor: "#0b1220",
  borderColor: "#334155",
  borderRadius: "8px",
  fontSize: "12px",
  color: "#f1f5f9",
};

export function AnalyticsCharts({
  history,
  modelAvailable,
  fireConfidence,
}: AnalyticsChartsProps) {
  const points = (history?.points ?? []).map((pt) => ({
    time: new Date(pt.timestamp).toLocaleTimeString([], {
      minute: "2-digit",
      second: "2-digit",
    }),
    mq2Raw: pt.mq2_raw,
    mq2Avg: pt.rolling_avg,
    temperatureC: pt.dht_valid ? pt.temperature_c : null,
    humidityPct: pt.dht_valid ? pt.humidity_pct : null,
  }));

  const hasDhtPoints = points.some((p) => p.temperatureC != null);
  const baseline = history?.baseline ?? null;
  const thresholdLine =
    baseline !== null && history ? baseline + history.threshold : null;

  return (
    <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {/* 1. Live MQ-135 Gas Sensor Trend from /api/telemetry/history */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm md:col-span-2">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              MQ-135 Gas Sensor Trend (Last 60s)
            </h3>
            <p className="text-xs text-slate-400">
              12-bit ADC &amp; Rolling Average (GPIO14)
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-300">
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-sky-400" />
              Raw ADC
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-amber-400" />
              Rolling Avg
            </span>
            {baseline !== null && (
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-emerald-400" />
                Baseline ({baseline.toFixed(0)})
              </span>
            )}
            {thresholdLine !== null && (
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-rose-400" />
                Threshold ({thresholdLine.toFixed(0)})
              </span>
            )}
          </div>
        </div>
        <div className="h-52 w-full">
          {points.length === 0 ? (
            <div className="flex h-full items-center justify-center rounded border border-slate-800 bg-[#090f1d] text-xs text-slate-500">
              No MQ-135 readings recorded in the last 60 seconds.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={points} margin={{ top: 6, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={24} />
                <YAxis domain={[0, "auto"]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
                <Tooltip contentStyle={tooltipStyle} />
                {baseline !== null && (
                  <ReferenceLine y={baseline} stroke="#34d399" strokeDasharray="4 4" />
                )}
                {thresholdLine !== null && (
                  <ReferenceLine y={thresholdLine} stroke="#f87171" strokeDasharray="4 4" />
                )}
                <Line type="monotone" dataKey="mq2Raw" name="MQ-135 Raw" stroke="#38bdf8" strokeWidth={1.75} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="mq2Avg" name="Rolling Avg" stroke="#fbbf24" strokeWidth={2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* 2. Live DHT11 Temperature & Humidity Trend */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm md:col-span-2">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              DHT11 Temperature &amp; Humidity Trend (Last 60s)
            </h3>
            <p className="text-xs text-slate-400">
              GPIO13 Digital Sensor (2s sampling, cached per snapshot)
            </p>
          </div>
          <div className="flex items-center gap-3 text-[11px] text-slate-300">
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-rose-400" />
              Temp (°C)
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-cyan-400" />
              Humidity (%)
            </span>
          </div>
        </div>
        <div className="h-44 w-full">
          {!hasDhtPoints ? (
            <div className="flex h-full items-center justify-center rounded border border-slate-800 bg-[#090f1d] text-xs text-slate-500">
              No valid DHT11 temperature/humidity readings in the last 60 seconds.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={points} margin={{ top: 6, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={24} />
                <YAxis domain={[0, 100]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Line type="monotone" dataKey="temperatureC" name="Temp (°C)" stroke="#fb7185" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="humidityPct" name="Humidity (%)" stroke="#22d3ee" strokeWidth={1.75} dot={false} connectNulls={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* 3. Fire-Only YOLO Vision Detection Status */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm md:col-span-2">
        <div className="mb-2 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Fire-Only Vision Inference
            </h3>
            <p className="text-xs text-slate-400">YOLO Flame / Fire Confidence</p>
          </div>
          <span
            className={`rounded px-2 py-0.5 text-xs font-medium ${
              modelAvailable
                ? "bg-emerald-500/15 text-emerald-300"
                : "bg-amber-500/15 text-amber-300"
            }`}
          >
            {modelAvailable ? "Fire Model Active" : "Model Not Loaded"}
          </span>
        </div>
        <div className="flex h-20 items-center justify-center rounded border border-slate-800 bg-[#090f1d] px-4 text-center text-xs text-slate-300">
          {!modelAvailable
            ? "Model Not Loaded — place weights at models/fire_smoke.pt to enable fire detection."
            : `Latest Fire Confidence: ${fireConfidence != null ? `${fireConfidence.toFixed(1)}%` : "N/A"}`}
        </div>
      </div>
    </section>
  );
}
