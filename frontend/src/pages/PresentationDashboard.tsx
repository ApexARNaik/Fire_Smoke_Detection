import {
  Activity,
  AlertOctagon,
  Camera,
  CheckCircle2,
  Cpu,
  Flame,
  Gauge,
  LayoutDashboard,
  Radio,
  Thermometer,
  Timer,
  Wind,
} from "lucide-react";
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
import {
  ANALYTICS_SERIES,
  MODULE_HEALTH_ITEMS,
  PRESENTATION_EVENTS,
} from "../data/presentationData";
import { FusionPanel } from "../components/FusionPanel";
import { MonitoringFrame } from "../components/MonitoringFrame";

interface PresentationDashboardProps {
  onNavigateMain: () => void;
}

const tooltipStyle = {
  backgroundColor: "#0b1220",
  borderColor: "#334155",
  borderRadius: "8px",
  fontSize: "11px",
  color: "#f1f5f9",
};

export function PresentationDashboard({
  onNavigateMain,
}: PresentationDashboardProps) {
  const latest = ANALYTICS_SERIES[ANALYTICS_SERIES.length - 1];

  return (
    <div className="min-h-screen bg-[#060b16] text-slate-100">
      <div className="mx-auto max-w-[1440px] space-y-4 px-5 py-4">
        {/* Hero Header */}
        <header className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800/90 bg-[#0b1324] px-5 py-3.5 shadow-md">
          <div className="flex items-center gap-3.5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-orange-500/40 bg-orange-500/15">
              <Flame className="h-6 w-6 text-orange-400" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-slate-50">
                Fire &amp; Smoke Detection System
              </h1>
              <p className="text-xs text-slate-400">
                Real-Time Hybrid Computer Vision (ESP32-CAM) &amp; MQ-2 Gas Sensor Fusion Architecture
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <span className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 font-medium text-emerald-300">
              <Radio className="h-3.5 w-3.5" />
              ESP32-CAM · COM9 @ 921600
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-md border border-red-500/50 bg-red-500/20 px-3 py-1.5 font-semibold text-red-200">
              <AlertOctagon className="h-3.5 w-3.5 text-red-400" />
              STATE: ALARM
            </span>
            <button
              type="button"
              onClick={onNavigateMain}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 font-medium text-slate-300 hover:bg-slate-800 hover:text-slate-100"
            >
              <LayoutDashboard className="h-3.5 w-3.5" />
              Operations View
            </button>
          </div>
        </header>

        {/* 6 Highlight Metric Cards */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded-xl border border-red-500/40 bg-[#0d1526] p-3.5 shadow-sm">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>System State</span>
              <Activity className="h-3.5 w-3.5 text-red-400" />
            </div>
            <div className="mt-1 text-xl font-bold text-red-400">ALARM</div>
            <div className="text-[11px] text-slate-400">Multi-Modal Active</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Fire Confidence</span>
              <Flame className="h-3.5 w-3.5 text-orange-400" />
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-orange-300">
              86.4%
            </div>
            <div className="text-[11px] text-slate-400">YOLOv8 Flame Class</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Smoke Confidence</span>
              <Wind className="h-3.5 w-3.5 text-sky-400" />
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-sky-300">
              74.2%
            </div>
            <div className="text-[11px] text-slate-400">YOLOv8 Smoke Class</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>MQ-2 Gas Reading</span>
              <Gauge className="h-3.5 w-3.5 text-amber-400" />
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-amber-300">
              {latest.mq2Raw} ADC
            </div>
            <div className="text-[11px] text-slate-400">Baseline: 408 ADC</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Temperature</span>
              <Thermometer className="h-3.5 w-3.5 text-rose-400" />
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-rose-300">
              {latest.temperature.toFixed(1)}°C
            </div>
            <div className="text-[11px] text-slate-400">+13.4°C Rise</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-3.5 shadow-sm">
            <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-wider text-slate-400">
              <span>Latency &amp; FPS</span>
              <Timer className="h-3.5 w-3.5 text-emerald-400" />
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-emerald-300">
              38 ms
            </div>
            <div className="text-[11px] text-slate-400">5.4 FPS · Uptime 00:18:42</div>
          </div>
        </div>

        {/* Main Presentation Grid */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Left 7 cols: Camera + Fusion Decision */}
          <div className="space-y-4 lg:col-span-7">
            <section className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
              <div className="mb-2.5 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Camera className="h-4 w-4 text-sky-400" />
                  <h2 className="text-sm font-semibold text-slate-100">
                    Central Visual &amp; Bounding-Box Detection Feed
                  </h2>
                </div>
                <span className="font-mono text-xs text-slate-400">
                  160×120 RGB565→JPEG · 5.4 FPS
                </span>
              </div>

              <MonitoringFrame
                liveStreamActive={false}
                frameId={1842}
                fps={5.4}
                fireConfidence={86.4}
                smokeConfidence={74.2}
                showDetections={true}
                compact={true}
              />
            </section>

            <FusionPanel
              state="ALARM"
              fireConfidence={86.4}
              smokeConfidence={74.2}
              mq2Raw={latest.mq2Raw}
              mq2ThresholdLine={latest.threshold}
              temperatureC={latest.temperature}
              reason="Persistent flame (86.4%) corroborated by MQ-2 anomaly (742 ADC)"
            />
          </div>

          {/* Right 5 cols: 2 Trend Charts + Health + Alerts */}
          <div className="space-y-4 lg:col-span-5">
            {/* Chart 1: MQ-2 Gas Trend */}
            <section className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-100">
                  MQ-2 Gas Concentration Trend (ADC)
                </h2>
                <span className="text-[11px] text-rose-300">Threshold: 658 ADC</span>
              </div>
              <div className="h-40 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={ANALYTICS_SERIES} margin={{ top: 4, right: 8, left: -14, bottom: 0 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={20} />
                    <YAxis domain={[350, 800]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <ReferenceLine y={408} stroke="#34d399" strokeDasharray="4 4" />
                    <ReferenceLine y={658} stroke="#f87171" strokeDasharray="4 4" />
                    <Line type="monotone" dataKey="mq2Raw" name="MQ-2 Raw" stroke="#38bdf8" strokeWidth={2} dot={false} isAnimationActive={false} />
                    <Line type="monotone" dataKey="mq2Avg" name="Rolling Avg" stroke="#fbbf24" strokeWidth={2} dot={false} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* Chart 2: Fire & Smoke Confidence */}
            <section className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-100">
                  Vision Detection Confidence (%)
                </h2>
                <div className="flex items-center gap-3 text-[11px]">
                  <span className="text-orange-300">Fire: 86%</span>
                  <span className="text-sky-300">Smoke: 74%</span>
                </div>
              </div>
              <div className="h-40 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={ANALYTICS_SERIES} margin={{ top: 4, right: 8, left: -14, bottom: 0 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} minTickGap={20} />
                    <YAxis domain={[0, 100]} stroke="#64748b" tick={{ fontSize: 10, fill: "#94a3b8" }} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Area type="monotone" dataKey="fireConf" name="Fire (%)" stroke="#f97316" fill="#f97316" fillOpacity={0.18} strokeWidth={2} isAnimationActive={false} />
                    <Area type="monotone" dataKey="smokeConf" name="Smoke (%)" stroke="#38bdf8" fill="#38bdf8" fillOpacity={0.15} strokeWidth={2} isAnimationActive={false} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* Compact Module Health & Stack */}
            <section className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
              <div className="mb-2.5 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-sky-400" />
                  <h2 className="text-sm font-semibold text-slate-100">
                    System Modules &amp; Stack
                  </h2>
                </div>
                <span className="text-[11px] text-emerald-300">6/6 Operational</span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {MODULE_HEALTH_ITEMS.map((m) => (
                  <div
                    key={m.name}
                    className="flex items-center justify-between rounded-md border border-slate-800 bg-[#090f1d] px-2.5 py-1.5"
                  >
                    <span className="truncate text-slate-200">{m.name}</span>
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  </div>
                ))}
              </div>
            </section>

            {/* Recent Alerts Summary */}
            <section className="rounded-xl border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
              <h2 className="mb-2 text-sm font-semibold text-slate-100">
                Recent Alerts &amp; Events
              </h2>
              <div className="space-y-1.5 text-xs">
                {PRESENTATION_EVENTS.slice(0, 3).map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-center justify-between gap-2 rounded-md border border-slate-800/80 bg-[#090f1d] px-2.5 py-1.5"
                  >
                    <div className="flex items-center gap-2 truncate">
                      <span className="font-mono text-[11px] text-slate-400">
                        {ev.timestamp}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          ev.severity === "CRITICAL"
                            ? "bg-red-500/20 text-red-300"
                            : ev.severity === "WARNING"
                              ? "bg-amber-500/20 text-amber-300"
                              : "bg-emerald-500/15 text-emerald-300"
                        }`}
                      >
                        {ev.severity}
                      </span>
                      <span className="truncate text-slate-200">{ev.eventType}</span>
                    </div>
                    <span className="shrink-0 text-[11px] text-slate-400">
                      {ev.actionStatus}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
