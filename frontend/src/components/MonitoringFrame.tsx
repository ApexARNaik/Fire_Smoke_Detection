interface MonitoringFrameProps {
  liveStreamActive: boolean;
  frameId: number;
  fps: number;
  fireConfidence: number;
  smokeConfidence?: number;
  showDetections?: boolean;
  showSmokeBox?: boolean;
  compact?: boolean;
}

export function MonitoringFrame({
  liveStreamActive,
  frameId,
  fps,
  fireConfidence,
  smokeConfidence = 0,
  showDetections = true,
  showSmokeBox = false,
  compact = false,
}: MonitoringFrameProps) {
  if (liveStreamActive) {
    return (
      <div className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden rounded-lg border border-slate-700/80 bg-slate-950">
        <img
          src="/api/video/stream"
          alt="Live ESP32-CAM stream"
          className="h-full w-full object-contain"
          style={{ imageRendering: "auto" }}
        />
      </div>
    );
  }

  return (
    <div
      className={`relative w-full overflow-hidden rounded-lg border border-slate-700/80 bg-[#050a14] ${
        compact ? "aspect-[16/10]" : "aspect-[4/3]"
      }`}
    >
      <svg
        viewBox="0 0 640 480"
        className="h-full w-full select-none"
        preserveAspectRatio="xMidYMid slice"
      >
        <defs>
          <linearGradient id="wallGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#0f172a" />
            <stop offset="65%" stopColor="#172033" />
            <stop offset="100%" stopColor="#0b1120" />
          </linearGradient>
          <linearGradient id="benchGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#1e293b" />
            <stop offset="100%" stopColor="#0f172a" />
          </linearGradient>
          <radialGradient id="fireGlow" cx="50%" cy="60%" r="50%">
            <stop offset="0%" stopColor="#ff7b00" stopOpacity="0.48" />
            <stop offset="55%" stopColor="#ef4444" stopOpacity="0.16" />
            <stop offset="100%" stopColor="#ef4444" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="smokePlume" cx="50%" cy="50%" r="55%">
            <stop offset="0%" stopColor="#94a3b8" stopOpacity="0.48" />
            <stop offset="55%" stopColor="#64748b" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#334155" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="flameOuter" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#dc2626" />
            <stop offset="55%" stopColor="#f97316" />
            <stop offset="100%" stopColor="#fde047" />
          </linearGradient>
          <linearGradient id="flameInner" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#f97316" />
            <stop offset="60%" stopColor="#facc15" />
            <stop offset="100%" stopColor="#fef9c3" />
          </linearGradient>
        </defs>

        {/* Lab / corridor background */}
        <rect width="640" height="480" fill="url(#wallGrad)" />
        {/* Subtle wall panel lines */}
        <line x1="120" y1="0" x2="120" y2="335" stroke="#1e293b" strokeWidth="1.5" />
        <line x1="520" y1="0" x2="520" y2="335" stroke="#1e293b" strokeWidth="1.5" />
        <rect x="60" y="65" width="130" height="80" rx="4" fill="#0b1324" stroke="#23314a" strokeWidth="1.5" />
        <rect x="455" y="75" width="110" height="150" rx="4" fill="#0d1528" stroke="#23314a" strokeWidth="1.5" />

        {/* Workbench surface */}
        <polygon points="0,335 640,335 640,480 0,480" fill="url(#benchGrad)" />
        <line x1="0" y1="335" x2="640" y2="335" stroke="#334155" strokeWidth="2" />

        {/* Subtle ambient fire illumination on workbench */}
        {showDetections && <ellipse cx="325" cy="340" rx="190" ry="85" fill="url(#fireGlow)" />}

        {/* Rising smoke plume */}
        {showDetections && (
          <g>
            <ellipse cx="305" cy="185" rx="95" ry="62" fill="url(#smokePlume)" />
            <ellipse cx="345" cy="145" rx="85" ry="54" fill="url(#smokePlume)" />
            <ellipse cx="285" cy="125" rx="70" ry="44" fill="url(#smokePlume)" />
          </g>
        )}

        {/* Burner / ignition source tray on workbench */}
        <rect x="275" y="328" width="96" height="16" rx="3" fill="#0f172a" stroke="#475569" strokeWidth="1.5" />

        {/* Flame visual */}
        {showDetections && (
          <g transform="translate(322, 330)">
            <path
              d="M 0,-118 C 28,-82 44,-46 34,-12 C 28,6 -28,6 -34,-12 C -44,-46 -22,-78 0,-118 Z"
              fill="url(#flameOuter)"
              opacity="0.92"
            />
            <path
              d="M -2,-86 C 18,-56 26,-32 18,-8 C 12,4 -16,4 -20,-8 C -26,-32 -14,-56 -2,-86 Z"
              fill="url(#flameInner)"
              opacity="0.95"
            />
          </g>
        )}

        {/* Subtle scanline / sensor grid overlay */}
        <g opacity="0.14" stroke="#64748b" strokeWidth="0.7">
          <line x1="0" y1="120" x2="640" y2="120" />
          <line x1="0" y1="240" x2="640" y2="240" />
          <line x1="0" y1="360" x2="640" y2="360" />
          <line x1="160" y1="0" x2="160" y2="480" />
          <line x1="320" y1="0" x2="320" y2="480" />
          <line x1="480" y1="0" x2="480" y2="480" />
        </g>

        {/* Smoke Bounding Box (disabled in fire-only mode) */}
        {showDetections && showSmokeBox && (
          <g>
            <rect
              x="202"
              y="76"
              width="232"
              height="164"
              fill="rgba(56, 189, 248, 0.06)"
              stroke="#38bdf8"
              strokeWidth="2.5"
              rx="3"
            />
            <rect x="202" y="52" width="136" height="24" fill="#0284c7" rx="2" />
            <text
              x="210"
              y="68"
              fill="#f8fafc"
              fontSize="13"
              fontWeight="700"
              fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
            >
              smoke {(smokeConfidence / 100).toFixed(2)}
            </text>
          </g>
        )}

        {/* Fire Bounding Box */}
        {showDetections && (
          <g>
            <rect
              x="266"
              y="204"
              width="116"
              height="146"
              fill="rgba(239, 68, 68, 0.08)"
              stroke="#ef4444"
              strokeWidth="2.5"
              rx="3"
            />
            <rect x="266" y="180" width="112" height="24" fill="#dc2626" rx="2" />
            <text
              x="274"
              y="196"
              fill="#fef2f2"
              fontSize="13"
              fontWeight="700"
              fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
            >
              fire {(fireConfidence / 100).toFixed(2)}
            </text>
          </g>
        )}

        {/* Top-left camera HUD */}
        <rect x="14" y="14" width="236" height="26" rx="4" fill="rgba(2, 6, 23, 0.78)" stroke="#334155" strokeWidth="1" />
        <circle cx="28" cy="27" r="4.5" fill="#10b981" />
        <text
          x="40"
          y="31"
          fill="#e2e8f0"
          fontSize="12"
          fontWeight="600"
          fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
        >
          CAM-01 · GC2145 · 160×120
        </text>

        {/* Top-right frame & FPS HUD */}
        <rect x="468" y="14" width="158" height="26" rx="4" fill="rgba(2, 6, 23, 0.78)" stroke="#334155" strokeWidth="1" />
        <text
          x="478"
          y="31"
          fill="#cbd5e1"
          fontSize="12"
          fontWeight="600"
          fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
        >
          F#{frameId} · {fps.toFixed(1)} FPS
        </text>
      </svg>
    </div>
  );
}
