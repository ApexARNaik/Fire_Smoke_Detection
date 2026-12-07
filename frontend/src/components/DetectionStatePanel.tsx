import { AlertOctagon, AlertTriangle, CheckCircle2, Wrench } from "lucide-react";
import type { DetectionState, SystemStatusResponse } from "../types/api";

interface DetectionStatePanelProps {
  status: SystemStatusResponse | null;
}

const stateStyles: Record<
  DetectionState,
  { border: string; bg: string; text: string; Icon: typeof CheckCircle2 }
> = {
  NORMAL: {
    border: "border-emerald-500/40",
    bg: "bg-emerald-500/10",
    text: "text-emerald-300",
    Icon: CheckCircle2,
  },
  SUSPECT: {
    border: "border-amber-500/40",
    bg: "bg-amber-500/10",
    text: "text-amber-300",
    Icon: AlertTriangle,
  },
  ALARM: {
    border: "border-red-500/60",
    bg: "bg-red-500/15",
    text: "text-red-300",
    Icon: AlertOctagon,
  },
  FAULT: {
    border: "border-slate-500/40",
    bg: "bg-slate-800/70",
    text: "text-slate-200",
    Icon: Wrench,
  },
};

export function DetectionStatePanel({ status }: DetectionStatePanelProps) {
  const state: DetectionState = status?.detection_state ?? "FAULT";
  const { border, bg, text, Icon } = stateStyles[state];

  return (
    <section className={`rounded-lg border p-4 ${border} ${bg}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Icon className={`h-6 w-6 ${text}`} />
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-400">
              Detection System State
            </div>
            <div className={`text-xl font-bold tracking-tight ${text}`}>
              {state}
            </div>
          </div>
        </div>
        <div className="text-right text-xs">
          <div className="text-slate-400">Alarm Status</div>
          <div
            className={`font-semibold ${
              status?.alarm_status === "ALARM"
                ? "text-red-300"
                : status?.alarm_status === "SUSPECT"
                  ? "text-amber-300"
                  : "text-slate-300"
            }`}
          >
            {status?.alarm_status ?? "NONE"}
          </div>
        </div>
      </div>

      <p className="mt-2.5 rounded border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs text-slate-200">
        {status?.state_reason ?? "Waiting for backend status..."}
      </p>

      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div className="rounded border border-slate-800 bg-slate-950/50 px-2.5 py-1.5">
          <div className="text-slate-400">Device Health</div>
          <div
            className={`font-semibold ${
              status?.device_health === "OK"
                ? "text-emerald-300"
                : status?.device_health === "DEGRADED"
                  ? "text-amber-300"
                  : "text-red-300"
            }`}
          >
            {status?.device_health ?? "FAULT"}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-400">
            {status?.health_reason ?? "Backend unreachable"}
          </div>
        </div>

        <div className="rounded border border-slate-800 bg-slate-950/50 px-2.5 py-1.5">
          <div className="text-slate-400">Prototype Notice</div>
          <div className="mt-0.5 text-[11px] text-slate-400">
            Academic prototype only. Thresholds are unvalidated demonstration defaults.
          </div>
        </div>
      </div>
    </section>
  );
}
