import { Camera, Cpu } from "lucide-react";
import type { DetectionsLatestResponse } from "../types/api";

interface LiveCameraPanelProps {
  cameraAvailable: boolean;
  cameraFps: number;
  inferenceFps: number;
  detections: DetectionsLatestResponse | null;
  simulationActive: boolean;
}

export function LiveCameraPanel({
  cameraAvailable,
  cameraFps,
  inferenceFps,
  detections,
  simulationActive,
}: LiveCameraPanelProps) {
  const modelAvailable = detections?.model_available ?? false;
  const modelStatus = detections?.model_status ?? "Model Not Loaded";

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Camera className="h-4 w-4 text-slate-300" />
          <h2 className="text-sm font-semibold text-slate-100">Live Camera Feed</h2>
          {simulationActive && (
            <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[11px] font-medium text-cyan-300">
              SIMULATED
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span
            className={`rounded px-2 py-0.5 font-medium ${
              cameraAvailable
                ? "bg-emerald-500/15 text-emerald-300"
                : "bg-red-500/15 text-red-300"
            }`}
          >
            {cameraAvailable ? "Camera Online" : "Camera Unavailable"}
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium ${
              modelAvailable
                ? "bg-emerald-500/15 text-emerald-300"
                : "bg-amber-500/15 text-amber-300"
            }`}
          >
            <Cpu className="h-3 w-3" />
            {modelAvailable ? "YOLO Active" : "Model Not Loaded"}
          </span>
        </div>
      </div>

      <div className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden rounded border border-slate-800 bg-slate-950">
        <img
          src="/api/video/stream"
          alt="Live ESP32-CAM MJPEG stream"
          className="h-full w-full object-contain"
        />
        {!cameraAvailable && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-slate-950/60">
            <span className="rounded border border-slate-700 bg-slate-900/90 px-3 py-1.5 text-xs font-medium text-slate-300">
              Waiting for camera frames...
            </span>
          </div>
        )}
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
        <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
          <div className="text-slate-400">Camera FPS</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {cameraAvailable ? cameraFps.toFixed(1) : "—"}
          </div>
        </div>
        <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
          <div className="text-slate-400">Inference FPS</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {modelAvailable ? inferenceFps.toFixed(1) : "—"}
          </div>
        </div>
        <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
          <div className="text-slate-400">Inference Latency</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {detections?.inference_latency_ms != null
              ? `${detections.inference_latency_ms.toFixed(1)} ms`
              : "—"}
          </div>
        </div>
        <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
          <div className="text-slate-400">Frame ID</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {detections?.frame_id != null ? `#${detections.frame_id}` : "—"}
          </div>
        </div>
      </div>

      {!modelAvailable && (
        <p className="mt-2 text-xs text-amber-300/90">
          {modelStatus}. Camera and MQ-2 monitoring continue in limited operating mode.
        </p>
      )}
    </section>
  );
}
