import { Camera, Cpu } from "lucide-react";

interface LiveCameraPanelProps {
  backendReachable: boolean;
  serialConnected: boolean;
  cameraAvailable: boolean;
  frameId: number | null;
  fps: number | null;
  inferenceLatencyMs: number | null;
  modelAvailable: boolean;
  modelStatusLabel: string;
}

export function LiveCameraPanel({
  backendReachable,
  serialConnected,
  cameraAvailable,
  frameId,
  fps,
  inferenceLatencyMs,
  modelAvailable,
  modelStatusLabel,
}: LiveCameraPanelProps) {
  const showStream = backendReachable && cameraAvailable;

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
          <span
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 font-medium ${
              showStream
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : "border-red-500/30 bg-red-500/10 text-red-300"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                showStream ? "bg-emerald-400" : "bg-red-400"
              }`}
            />
            {showStream
              ? "Stream Active"
              : serialConnected
                ? "Waiting for Frames"
                : "Camera Offline"}
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-0.5 font-medium ${
              modelAvailable
                ? "border-sky-500/30 bg-sky-500/10 text-sky-300"
                : "border-amber-500/30 bg-amber-500/10 text-amber-300"
            }`}
          >
            <Cpu className="h-3 w-3" />
            {modelAvailable ? "YOLO Active" : "Model Not Loaded"}
          </span>
        </div>
      </div>

      <div className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden rounded-lg border border-slate-700/80 bg-slate-950">
        {showStream ? (
          <img
            src="/api/video/stream"
            alt="Live ESP32-CAM MJPEG stream"
            className="h-full w-full object-contain"
          />
        ) : (
          <div className="flex flex-col items-center justify-center gap-2 px-4 text-center">
            <Camera className="h-8 w-8 text-slate-600" />
            <div className="text-sm font-semibold text-slate-300">
              {!backendReachable
                ? "Camera Offline — Backend Unreachable"
                : serialConnected
                  ? "Waiting for Frames..."
                  : "Camera Offline"}
            </div>
            <div className="text-xs text-slate-500">
              {serialConnected
                ? "Waiting for ESP32-CAM frame packet on UART."
                : "Connect ESP32-CAM on COM9 to begin live streaming."}
            </div>
          </div>
        )}
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-4">
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Frame ID</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {showStream && frameId != null ? `#${frameId}` : "N/A"}
          </div>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Resolution</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {showStream ? "160 × 120" : "N/A"}
          </div>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Camera FPS</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {showStream && fps != null ? `${fps.toFixed(1)} FPS` : "N/A"}
          </div>
        </div>
        <div className="rounded-md border border-slate-800 bg-[#090f1d] px-3 py-2">
          <div className="text-[11px] text-slate-400">Inference Latency</div>
          <div className="font-mono text-sm font-semibold text-slate-100">
            {showStream && modelAvailable && inferenceLatencyMs != null
              ? `${inferenceLatencyMs.toFixed(0)} ms`
              : "N/A"}
          </div>
        </div>
      </div>

      {!modelAvailable && (
        <p className="mt-2 text-xs text-amber-300/90">
          {modelStatusLabel}. Raw camera stream and MQ-2 monitoring remain active.
        </p>
      )}
    </section>
  );
}
