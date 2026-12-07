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

interface GasSensorChartProps {
  history: TelemetryHistoryResponse | null;
}

export function GasSensorChart({ history }: GasSensorChartProps) {
  const points = (history?.points ?? []).map((pt) => ({
    ...pt,
    timeLabel: new Date(pt.timestamp).toLocaleTimeString([], {
      minute: "2-digit",
      second: "2-digit",
    }),
  }));

  const baseline = history?.baseline ?? null;
  const thresholdLine =
    baseline !== null && history ? baseline + history.threshold : null;

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">
            MQ-2 Gas Sensor Trend (Last 60s)
          </h2>
          <p className="text-xs text-slate-400">
            Raw 12-bit ADC values (0–4095) &amp; rolling average
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs text-slate-300">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-sky-400" />
            Raw ADC
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-amber-400" />
            Rolling Avg
          </span>
          {baseline !== null && (
            <span className="inline-flex items-center gap-1.5">
              <span className="h-0.5 w-3 bg-emerald-400" />
              Baseline ({baseline.toFixed(0)})
            </span>
          )}
          {thresholdLine !== null && (
            <span className="inline-flex items-center gap-1.5">
              <span className="h-0.5 w-3 bg-red-400" />
              Threshold ({thresholdLine.toFixed(0)})
            </span>
          )}
        </div>
      </div>

      <div className="h-60 w-full">
        {points.length === 0 ? (
          <div className="flex h-full items-center justify-center rounded border border-slate-800 bg-slate-950 text-xs text-slate-500">
            No MQ-2 readings in the last 60 seconds.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={points} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis
                dataKey="timeLabel"
                stroke="#64748b"
                tick={{ fontSize: 11, fill: "#94a3b8" }}
                minTickGap={24}
              />
              <YAxis
                domain={[0, "auto"]}
                stroke="#64748b"
                tick={{ fontSize: 11, fill: "#94a3b8" }}
                width={45}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0f172a",
                  borderColor: "#334155",
                  fontSize: "12px",
                  color: "#f1f5f9",
                }}
              />
              {baseline !== null && (
                <ReferenceLine
                  y={baseline}
                  stroke="#34d399"
                  strokeDasharray="4 4"
                />
              )}
              {thresholdLine !== null && (
                <ReferenceLine
                  y={thresholdLine}
                  stroke="#f87171"
                  strokeDasharray="4 4"
                />
              )}
              <Line
                type="monotone"
                dataKey="mq2_raw"
                name="MQ-2 Raw"
                stroke="#38bdf8"
                strokeWidth={1.5}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="rolling_avg"
                name="Rolling Avg"
                stroke="#fbbf24"
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </section>
  );
}
