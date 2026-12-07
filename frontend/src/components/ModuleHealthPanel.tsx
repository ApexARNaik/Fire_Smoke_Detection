import { CheckCircle2, Cpu, HardDrive } from "lucide-react";
import { MODULE_HEALTH_ITEMS, SYSTEM_DETAILS } from "../data/presentationData";

export function ModuleHealthPanel() {
  return (
    <div className="space-y-4">
      <section className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <Cpu className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold text-slate-100">
            Device Health &amp; Module Status
          </h2>
        </div>

        <div className="space-y-2">
          {MODULE_HEALTH_ITEMS.map((item) => (
            <div
              key={item.name}
              className="flex items-center justify-between rounded-md border border-slate-800/80 bg-[#090f1d] px-3 py-2 text-xs"
            >
              <div>
                <div className="font-medium text-slate-100">{item.name}</div>
                <div className="text-[11px] text-slate-400">{item.detail}</div>
              </div>
              <span className="inline-flex items-center gap-1 rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                <CheckCircle2 className="h-3 w-3" />
                {item.status}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-slate-800/90 bg-[#0d1526] p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <HardDrive className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-slate-100">
            System Configuration Details
          </h2>
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs">
          {SYSTEM_DETAILS.map((d) => (
            <div
              key={d.label}
              className="rounded-md border border-slate-800/80 bg-[#090f1d] px-3 py-2"
            >
              <div className="text-[11px] text-slate-400">{d.label}</div>
              <div className="mt-0.5 font-mono font-medium text-slate-100">
                {d.value}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
