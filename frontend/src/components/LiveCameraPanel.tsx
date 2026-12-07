import { Camera, Cpu } from "lucide-react";
import { MonitoringFrame } from "./MonitoringFrame";

interface LiveCameraPanelProps {
  liveStreamActive: boolean;
  frameId: number;
  fps: number;
  inferenceLatencyMs: number;
  fireConfidence: number;
  smokeConfidence: number;
  modelStatusLabel: string;
}

export function LiveCameraPanel({
  liveStreamActive,
  frameId,
  fps,
  inferenceLatencyMs,
  fireConfidence,
  smokeConfidence,
  modelStatusLabel,
}: LiveCameraPanelProps) {
  return (
    <section className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Camera className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">
            Live Visual Monitoring Feed
          </h2>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-medium text-emerald-300">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            Stream Active
          </span>
          <span className="inline-flex items-center gap-1 rounded-md border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 font-medium text-sky-300">
            <Cpu className="h-3 w-3" />
            {modelStatusLabel}
          </span>
        </div>
      </div>

      <MonitoringFrame
        liveStreamActive={liveStreamActive}
        frameId={frameId}
        fps={fps}
        fireConfidence={fireConfidence}
        smokeConfidence={smokeConfidence}
        showDetections={true}
      />

      <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-4">
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Frame ID</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            #{frameId}
          </div>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Resolution</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            160 × 120
          </div>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Camera FPS</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {fps.toFixed(1)} FPS
          </div>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Inference Latency</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {inferenceLatencyMs.toFixed(0)} ms
          </div>
        </div>
      </div>
    </section>
  );
}
