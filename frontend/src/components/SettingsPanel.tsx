import { useEffect, useState } from "react";
import { Save, Settings } from "lucide-react";
import { api } from "../services/api";
import type { ConfigSchema } from "../types/api";

interface SettingsPanelProps {
  config: ConfigSchema | null;
  onSaved: () => Promise<void>;
}

export function SettingsPanel({ config, onSaved }: SettingsPanelProps) {
  const [yoloConf, setYoloConf] = useState(0.45);
  const [persistenceS, setPersistenceS] = useState(2.0);
  const [mq2Threshold, setMq2Threshold] = useState(250);
  const [serialPort, setSerialPort] = useState("COM9");
  const [serialBaud, setSerialBaud] = useState(921600);
  const [simMode, setSimMode] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setYoloConf(config.yolo_confidence_threshold);
      setPersistenceS(config.fusion_persistence_seconds);
      setMq2Threshold(config.mq2_anomaly_threshold);
      setSerialPort(config.serial_port);
      setSerialBaud(config.serial_baudrate);
      setSimMode(config.simulation_mode);
    }
  }, [config]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.updateConfig({
        yolo_confidence_threshold: yoloConf,
        fusion_persistence_seconds: persistenceS,
        mq2_anomaly_threshold: mq2Threshold,
        serial_port: serialPort,
        serial_baudrate: serialBaud,
        simulation_mode: simMode,
      });
      await onSaved();
      setMsg("Settings updated.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex items-center gap-2">
        <Settings className="h-4 w-4 text-slate-300" />
        <h2 className="text-sm font-semibold text-slate-100">
          Detection &amp; Acquisition Settings
        </h2>
      </div>

      <form onSubmit={handleSave} className="space-y-3 text-xs">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-slate-400">
              YOLO Confidence Threshold
            </label>
            <input
              type="number"
              step="0.05"
              min="0.05"
              max="0.99"
              value={yoloConf}
              onChange={(e) => setYoloConf(Number(e.target.value))}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-slate-400">
              Persistence Duration (s)
            </label>
            <input
              type="number"
              step="0.5"
              min="0"
              max="30"
              value={persistenceS}
              onChange={(e) => setPersistenceS(Number(e.target.value))}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-slate-400">
              MQ-2 Anomaly Delta (ADC)
            </label>
            <input
              type="number"
              step="10"
              min="10"
              max="4095"
              value={mq2Threshold}
              onChange={(e) => setMq2Threshold(Number(e.target.value))}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-slate-400">Default Serial Port</label>
            <input
              type="text"
              value={serialPort}
              onChange={(e) => setSerialPort(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-slate-400">Default Baud Rate</label>
            <input
              type="number"
              value={serialBaud}
              onChange={(e) => setSerialBaud(Number(e.target.value))}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-slate-100"
            />
          </div>

          <div className="flex items-end pb-1">
            <label className="inline-flex cursor-pointer items-center gap-2 text-slate-200">
              <input
                type="checkbox"
                checked={simMode}
                onChange={(e) => setSimMode(e.target.checked)}
                className="h-4 w-4 rounded border-slate-700 bg-slate-950 text-cyan-500"
              />
              Simulation Mode
            </label>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <span className="text-[11px] text-slate-400">
            {config?.unvalidated_defaults_notice ??
              "Thresholds are unvalidated academic prototype defaults."}
          </span>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" />
            Save Settings
          </button>
        </div>

        {msg && <div className="text-xs text-emerald-300">{msg}</div>}
      </form>
    </section>
  );
}
