import { useEffect, useState } from "react";
import { Bell, BellOff, Plug, RefreshCw, RotateCcw, SlidersHorizontal, Unplug, Volume2 } from "lucide-react";
import { api } from "../services/api";
import type { ConfigSchema, SerialPortInfo, SystemStatusResponse } from "../types/api";

interface DeviceControlPanelProps {
  ports: SerialPortInfo[];
  connected: boolean;
  simulationActive: boolean;
  modelAvailable: boolean;
  modelStatus: string;
  calibrated: boolean;
  config: ConfigSchema | null;
  systemStatus: SystemStatusResponse | null;
  onRefreshPorts: () => Promise<void>;
  onActionDone: () => Promise<void>;
}

const BAUD_RATES = [115200, 460800, 921600];

export function DeviceControlPanel({
  ports,
  connected,
  simulationActive,
  modelAvailable,
  modelStatus,
  calibrated,
  config,
  systemStatus,
  onRefreshPorts,
  onActionDone,
}: DeviceControlPanelProps) {
  const [selectedPort, setSelectedPort] = useState("COM9");
  const [baudrate, setBaudrate] = useState(921600);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setSelectedPort(config.serial_port);
      setBaudrate(config.serial_baudrate);
    }
  }, [config]);

  const handleConnect = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.connectDevice(selectedPort, baudrate);
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Connect failed");
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.disconnectDevice();
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Disconnect failed");
    } finally {
      setBusy(false);
    }
  };

  const handleCalibrate = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.calibrateBaseline();
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Calibration failed");
    } finally {
      setBusy(false);
    }
  };

  const handleResetBaseline = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.resetBaseline();
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleMute = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const nextMuted = !(systemStatus?.alarm_muted ?? false);
      const res = await api.setAlarmMute(nextMuted);
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Mute toggle failed");
    } finally {
      setBusy(false);
    }
  };

  const handleTestAlarm = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.testAlarm();
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Test alarm failed");
    } finally {
      setBusy(false);
    }
  };

  const handleAcknowledgeAlarm = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.acknowledgeAlarm();
      setFeedback(res.message);
      await onActionDone();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Acknowledge failed");
    } finally {
      setBusy(false);
    }
  };

  const portOptions = Array.from(
    new Set([selectedPort, ...ports.map((p) => p.device)].filter(Boolean))
  );

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <h2 className="mb-3 text-sm font-semibold text-slate-100">
        Device &amp; Sensor Controls
      </h2>

      <div className="space-y-3 text-xs">
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-slate-400">COM Port</label>
            <div className="flex gap-1.5">
              <select
                value={selectedPort}
                onChange={(e) => setSelectedPort(e.target.value)}
                disabled={connected || simulationActive}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100 disabled:opacity-50"
              >
                {portOptions.map((p) => {
                  const info = ports.find((x) => x.device === p);
                  return (
                    <option key={p} value={p}>
                      {info ? `${p} — ${info.description}` : p}
                    </option>
                  );
                })}
              </select>
              <button
                type="button"
                onClick={onRefreshPorts}
                title="Refresh COM ports"
                className="rounded border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-slate-200 hover:bg-slate-700"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-slate-400">Baud Rate</label>
            <select
              value={baudrate}
              onChange={(e) => setBaudrate(Number(e.target.value))}
              disabled={connected || simulationActive}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100 disabled:opacity-50"
            >
              {BAUD_RATES.map((b) => (
                <option key={b} value={b}>
                  {b}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {!connected ? (
            <button
              type="button"
              disabled={busy || simulationActive}
              onClick={handleConnect}
              className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Plug className="h-3.5 w-3.5" />
              Connect ESP32
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={handleDisconnect}
              className="inline-flex items-center gap-1.5 rounded bg-red-600 px-3 py-1.5 font-medium text-white hover:bg-red-500 disabled:opacity-50"
            >
              <Unplug className="h-3.5 w-3.5" />
              Disconnect
            </button>
          )}

          <button
            type="button"
            disabled={busy}
            onClick={handleCalibrate}
            className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 font-medium text-slate-100 hover:bg-slate-700 disabled:opacity-50"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Establish Baseline
          </button>

          {calibrated && (
            <button
              type="button"
              disabled={busy}
              onClick={handleResetBaseline}
              className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-medium text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Baseline
            </button>
          )}

          <button
            type="button"
            disabled={busy}
            onClick={handleToggleMute}
            className={`inline-flex items-center gap-1.5 rounded border px-3 py-1.5 font-medium disabled:opacity-50 ${
              systemStatus?.alarm_muted
                ? "border-amber-500/50 bg-amber-500/15 text-amber-200 hover:bg-amber-500/25"
                : "border-slate-700 bg-slate-800 text-slate-100 hover:bg-slate-700"
            }`}
          >
            {systemStatus?.alarm_muted ? (
              <>
                <BellOff className="h-3.5 w-3.5" />
                Unmute Alarm
              </>
            ) : (
              <>
                <Bell className="h-3.5 w-3.5" />
                Mute Alarm
              </>
            )}
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={handleTestAlarm}
            className="inline-flex items-center gap-1.5 rounded border border-orange-500/40 bg-orange-500/15 px-3 py-1.5 font-medium text-orange-200 hover:bg-orange-500/25 disabled:opacity-50"
          >
            <Volume2 className="h-3.5 w-3.5" />
            Test Alarm
          </button>

          {systemStatus?.alarm_status === "ALARM" && (
            <button
              type="button"
              disabled={busy}
              onClick={handleAcknowledgeAlarm}
              className="inline-flex items-center gap-1.5 rounded border border-red-500/50 bg-red-600/80 px-3 py-1.5 font-medium text-white hover:bg-red-500 disabled:opacity-50"
            >
              Acknowledge / Clear Alarm
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
            <div className="text-slate-400">Commanded Physical LED (Unverified)</div>
            <div className="mt-0.5 font-mono font-medium text-slate-200">
              {systemStatus?.commanded_led_state ?? "NONE"}
            </div>
          </div>
          <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
            <div className="text-slate-400">Laptop Speaker Alarm</div>
            <div
              className={`mt-0.5 font-medium ${
                systemStatus?.alarm_audible_active
                  ? "text-red-300"
                  : systemStatus?.alarm_muted
                    ? "text-amber-300"
                    : "text-slate-200"
              }`}
            >
              {systemStatus?.alarm_muted
                ? "Muted"
                : systemStatus?.alarm_simulation_suppressed
                  ? "Suppressed (Simulation)"
                  : systemStatus?.alarm_audible_active
                    ? "Sounding"
                    : systemStatus?.alarm_enabled
                      ? "Standby"
                      : "Disabled"}
              {systemStatus?.alarm_last_error
                ? ` — ${systemStatus.alarm_last_error}`
                : ""}
            </div>
          </div>
        </div>

        <div className="rounded border border-slate-800 bg-slate-950 px-3 py-2">
          <div className="text-slate-400">YOLO Model Status</div>
          <div
            className={`mt-0.5 font-medium ${
              modelAvailable ? "text-emerald-300" : "text-amber-300"
            }`}
          >
            {modelStatus}
          </div>
        </div>

        {feedback && (
          <div className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-slate-300">
            {feedback}
          </div>
        )}
      </div>
    </section>
  );
}
