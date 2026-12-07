import { useEffect, useState } from "react";
import { Activity, AlertTriangle, Radio, ShieldAlert } from "lucide-react";
import type { DetectionState } from "../types/api";

interface HeaderProps {
  connected: boolean;
  cameraAvailable: boolean;
  simulationActive: boolean;
  detectionState: DetectionState;
  backendReachable: boolean;
}

const stateBadgeClasses: Record<DetectionState, string> = {
  NORMAL: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  SUSPECT: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  ALARM: "bg-red-500/20 text-red-300 border-red-500/60",
  FAULT: "bg-slate-600/25 text-slate-300 border-slate-500/40",
};

export function Header({
  connected,
  cameraAvailable,
  simulationActive,
  detectionState,
  backendReachable,
}: HeaderProps) {
  const [now, setNow] = useState(() => new Date().toLocaleTimeString());

  useEffect(() => {
    const id = setInterval(() => setNow(new Date().toLocaleTimeString()), 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <header className="border-b border-slate-800 bg-slate-900/90 px-4 py-3">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <ShieldAlert className="h-6 w-6 text-amber-400" />
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-100">
              Fire &amp; Smoke Detection System
            </h1>
            <p className="text-xs text-slate-400">
              Academic Prototype &middot; ESP32-CAM + MQ-2 Sensor Fusion
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          {simulationActive && (
            <span className="inline-flex items-center gap-1.5 rounded border border-cyan-500/50 bg-cyan-500/15 px-2.5 py-1 font-semibold uppercase tracking-wide text-cyan-300">
              <AlertTriangle className="h-3.5 w-3.5" />
              Simulation Active
            </span>
          )}

          <span
            className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 font-medium ${
              !backendReachable
                ? "border-red-500/40 bg-red-500/15 text-red-300"
                : connected || (simulationActive && cameraAvailable)
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-slate-700 bg-slate-800 text-slate-300"
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            {!backendReachable
              ? "Backend Offline"
              : simulationActive
                ? "Simulated Stream"
                : connected
                  ? "ESP32 Connected"
                  : "Device Disconnected"}
          </span>

          <span
            className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 font-semibold ${stateBadgeClasses[detectionState]}`}
          >
            <Activity className="h-3.5 w-3.5" />
            State: {detectionState}
          </span>

          <span className="rounded border border-slate-800 bg-slate-950 px-2.5 py-1 font-mono text-slate-300">
            {now}
          </span>
        </div>
      </div>
    </header>
  );
}
