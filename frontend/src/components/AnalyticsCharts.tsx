import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AnalyticsPoint } from "../data/presentationData";

interface AnalyticsChartsProps {
  data: AnalyticsPoint[];
}

const tooltipStyle = {
  backgroundColor: "#0b1220",
  borderColor: "#334155",
  borderRadius: "8px",
  fontSize: "12px",
  color: "#f1f5f9",
};

export function AnalyticsCharts({ data }: AnalyticsChartsProps) {
  const baseline = data[0]?.baseline ?? 408;
  const threshold = data[0]?.threshold ?? 658;

  return (
    <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {/* 1. Gas Sensor Trend */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-2.5 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              MQ-2 Gas Sensor Trend
            </h3>
            <p className="text-xs text-slate-400">12-bit ADC &amp; Rolling Average</p>
          </div>
          <div className="flex items-center gap-3 text-[11px] text-slate-300">
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-sky-400" />
              Raw
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-amber-400" />
              Avg
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-0.5 w-3 bg-rose-400" />
              Threshold
            </span>
          </div>
        </div>
        <div className="h-48 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={20} />
              <YAxis domain={[350, 800]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
              <Tooltip contentStyle={tooltipStyle} />
              <ReferenceLine y={baseline} stroke="#34d399" strokeDasharray="4 4" />
              <ReferenceLine y={threshold} stroke="#f87171" strokeDasharray="4 4" />
              <Line type="monotone" dataKey="mq2Raw" name="MQ-2 Raw" stroke="#38bdf8" strokeWidth={1.75} dot={false} isAnimationActive={false} />
              <Line type="monotone" dataKey="mq2Avg" name="Rolling Avg" stroke="#fbbf24" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 2. Fire Confidence Trend */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-2.5 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Fire Confidence Trend
            </h3>
            <p className="text-xs text-slate-400">YOLOv8 Flame Detection (%)</p>
          </div>
          <span className="rounded bg-orange-500/15 px-2 py-0.5 font-mono text-xs font-semibold text-orange-300">
            {data[data.length - 1]?.fireConf ?? 0}%
          </span>
        </div>
        <div className="h-48 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="fireArea" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#f97316" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#f97316" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={20} />
              <YAxis domain={[0, 100]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
              <Tooltip contentStyle={tooltipStyle} />
              <ReferenceLine y={65} stroke="#ef4444" strokeDasharray="4 4" />
              <Area type="monotone" dataKey="fireConf" name="Fire Conf (%)" stroke="#f97316" fill="url(#fireArea)" strokeWidth={2} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 3. Smoke Confidence Trend */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-2.5 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Smoke Confidence Trend
            </h3>
            <p className="text-xs text-slate-400">YOLOv8 Smoke Plume (%)</p>
          </div>
          <span className="rounded bg-sky-500/15 px-2 py-0.5 font-mono text-xs font-semibold text-sky-300">
            {data[data.length - 1]?.smokeConf ?? 0}%
          </span>
        </div>
        <div className="h-48 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="smokeArea" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={20} />
              <YAxis domain={[0, 100]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Area type="monotone" dataKey="smokeConf" name="Smoke Conf (%)" stroke="#38bdf8" fill="url(#smokeArea)" strokeWidth={2} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 4. Temperature Trend */}
      <div className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-2.5 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Temperature Trend
            </h3>
            <p className="text-xs text-slate-400">Ambient Zone Thermal Profile (°C)</p>
          </div>
          <span className="rounded bg-rose-500/15 px-2 py-0.5 font-mono text-xs font-semibold text-rose-300">
            {data[data.length - 1]?.temperature.toFixed(1) ?? "28.4"}°C
          </span>
        </div>
        <div className="h-48 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={20} />
              <YAxis domain={[24, 48]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Line type="monotone" dataKey="temperature" name="Temperature (°C)" stroke="#fb7185" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </section>
  );
}
