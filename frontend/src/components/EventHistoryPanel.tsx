import { useState } from "react";
import { History, Image as ImageIcon, X } from "lucide-react";
import type { EventItem } from "../types/api";

interface EventHistoryPanelProps {
  items: EventItem[];
  total: number;
}

export function EventHistoryPanel({ items, total }: EventHistoryPanelProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-slate-300" />
          <h2 className="text-sm font-semibold text-slate-100">
            Event &amp; Transition History
          </h2>
        </div>
        <span className="text-xs text-slate-400">Total: {total}</span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400">
              <th className="py-2 pr-3 font-medium">Timestamp</th>
              <th className="py-2 pr-3 font-medium">Type</th>
              <th className="py-2 pr-3 font-medium">State</th>
              <th className="py-2 pr-3 font-medium">Reason</th>
              <th className="py-2 pr-3 font-medium">MQ-135</th>
              <th className="py-2 pr-3 font-medium">Temp / Hum</th>
              <th className="py-2 pr-3 font-medium">Fire Conf</th>
              <th className="py-2 pr-3 font-medium">Source</th>
              <th className="py-2 font-medium">Snapshot</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {items.length === 0 ? (
              <tr>
                <td colSpan={9} className="py-6 text-center text-slate-500">
                  No state transitions or alarm events recorded yet.
                </td>
              </tr>
            ) : (
              items.map((ev) => (
                <tr key={ev.id} className="hover:bg-slate-800/40">
                  <td className="whitespace-nowrap py-2 pr-3 font-mono text-slate-300">
                    {new Date(ev.timestamp).toLocaleTimeString()}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-3 text-slate-300">
                    {ev.event_type}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-3">
                    <span
                      className={`rounded px-1.5 py-0.5 font-semibold ${
                        ev.new_state === "ALARM"
                          ? "bg-red-500/20 text-red-300"
                          : ev.new_state === "SUSPECT"
                            ? "bg-amber-500/20 text-amber-300"
                            : ev.new_state === "NORMAL"
                              ? "bg-emerald-500/20 text-emerald-300"
                              : "bg-slate-700 text-slate-300"
                      }`}
                    >
                      {ev.new_state}
                    </span>
                  </td>
                  <td className="max-w-xs truncate py-2 pr-3 text-slate-300" title={ev.reason}>
                    {ev.reason}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-3 font-mono text-slate-300">
                    {ev.mq2_raw ?? "—"}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-3 font-mono text-slate-300">
                    {ev.temperature_c != null ? `${ev.temperature_c.toFixed(1)}°C` : "—"}
                    {" / "}
                    {ev.humidity_pct != null ? `${ev.humidity_pct.toFixed(0)}%` : "—"}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-3 font-mono text-slate-300">
                    {ev.fire_confidence != null ? `${(ev.fire_confidence * 100).toFixed(0)}%` : "—"}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-3">
                    <span
                      className={`rounded px-1.5 py-0.5 text-[11px] ${
                        ev.source_mode === "simulation"
                          ? "bg-cyan-500/15 text-cyan-300"
                          : "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {ev.source_mode}
                    </span>
                  </td>
                  <td className="whitespace-nowrap py-2">
                    {ev.snapshot_path ? (
                      <button
                        type="button"
                        onClick={() => setPreviewUrl(`/api/snapshots/${ev.snapshot_path}`)}
                        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-slate-200 hover:bg-slate-700"
                      >
                        <ImageIcon className="h-3 w-3" />
                        View
                      </button>
                    ) : (
                      <span className="text-slate-600">—</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {previewUrl && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          onClick={() => setPreviewUrl(null)}
        >
          <div
            className="max-w-lg rounded-lg border border-slate-700 bg-slate-900 p-3"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-2 flex items-center justify-between text-xs text-slate-300">
              <span>Alarm Snapshot</span>
              <button
                type="button"
                onClick={() => setPreviewUrl(null)}
                className="rounded p-1 hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <img src={previewUrl} alt="Alarm snapshot" className="rounded border border-slate-800" />
          </div>
        </div>
      )}
    </section>
  );
}
