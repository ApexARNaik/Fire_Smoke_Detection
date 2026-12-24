import { useEffect, useState } from "react";
import { Activity, Flame, LayoutDashboard, Presentation, Radio } from "lucide-react";
import type { DetectionState } from "../types/api";

interface HeaderProps {
  connected: boolean;
  simulationActive: boolean;
  backendReachable: boolean;
  serialPort: string;
  detectionState: DetectionState;
  activeRoute: "main" | "presentation";
  onNavigate: (route: "main" | "presentation") => void;
}

const stateBadgeClasses: Record<DetectionState, string> = {
  NORMAL: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  SUSPECT: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  ALARM: "bg-red-500/20 text-red-300 border-red-500/60",
  FAULT: "bg-slate-600/25 text-slate-300 border-slate-500/40",
};

export function Header({
  connected,
  simulationActive,
  backendReachable,
  serialPort,
  detectionState,
  activeRoute,
  onNavigate,
}: HeaderProps) {
  const [now, setNow] = useState(() =>
    new Date().toLocaleString([], {
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    })
  );

  useEffect(() => {
    const id = setInterval(
      () =>
        setNow(
          new Date().toLocaleString([], {
            month: "short",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          })
        ),
      1000
    );
    return () => clearInterval(id);
  }, []);

  return (
    <header className="border-b border-slate-800/90 bg-[#0b1220]/95 px-5 py-3 shadow-sm">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-orange-500/30 bg-orange-500/15">
            <Flame className="h-5 w-5 text-orange-400" />
          </div>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-50">
              Fire &amp; Smoke Detection System
            </h1>
            <p className="text-xs text-slate-400">
              Hybrid ESP32-CAM (Fire-Only Vision) + MQ-2 Gas Monitoring
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="mr-1 inline-flex rounded-lg border border-slate-800 bg-slate-950 p-0.5">
            <button
              type="button"
              onClick={() => onNavigate("main")}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition-colors ${
                activeRoute === "main"
                  ? "bg-slate-800 text-slate-100"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <LayoutDashboard className="h-3.5 w-3.5" />
              Operations
            </button>
            <button
              type="button"
              onClick={() => onNavigate("presentation")}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition-colors ${
                activeRoute === "presentation"
                  ? "bg-sky-600/25 text-sky-300"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Presentation className="h-3.5 w-3.5" />
              Presentation
            </button>
          </div>

          {backendReachable && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-medium ${
                simulationActive
                  ? "border-cyan-500/40 bg-cyan-500/10 text-cyan-300"
                  : connected
                    ? "border-indigo-500/40 bg-indigo-500/10 text-indigo-300"
                    : "border-slate-700 bg-slate-800 text-slate-400"
              }`}
            >
              {simulationActive
                ? "Simulation Mode"
                : connected
                  ? "Hardware Mode"
                  : "Disconnected"}
            </span>
          )}

          <span
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-medium ${
              !backendReachable
                ? "border-red-500/40 bg-red-500/10 text-red-300"
                : connected
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/40 bg-amber-500/10 text-amber-300"
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            {!backendReachable
              ? "Backend Offline"
              : simulationActive
                ? "Simulated Stream"
                : connected
                  ? `${serialPort} · Connected`
                  : `${serialPort} · Disconnected`}
          </span>

          <span
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-semibold ${stateBadgeClasses[detectionState]}`}
          >
            <Activity className="h-3.5 w-3.5" />
            System: {backendReachable ? detectionState : "N/A"}
          </span>

          <span className="rounded-md border border-slate-800 bg-slate-950 px-2.5 py-1 font-mono text-slate-300">
            {now}
          </span>
        </div>
      </div>
    </header>
  );
}
