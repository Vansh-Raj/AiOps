import { useState } from "react";
import { api } from "../api/client";
import ChartCard from "./ChartCard";

const WORKLOADS = ["normal", "idle", "ramp", "spike", "stress"];
const WORKLOAD_COLORS = {
  normal: "bg-good/20 text-good border-good/40",
  idle:   "bg-accent/20 text-accent border-accent/40",
  ramp:   "bg-warn/20 text-warn border-warn/40",
  spike:  "bg-predict/20 text-predict border-predict/40",
  stress: "bg-danger/20 text-danger border-danger/40",
};

export default function ScalingControl({ currentReplicas, currentWorkload, onAction }) {
  const [replicas, setReplicas] = useState(currentReplicas ?? 2);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [msg, setMsg] = useState(null);

  async function applyReplicas() {
    setSaving(true);
    setMsg(null);
    try {
      await api.setReplicas(replicas);
      setMsg({ type: "ok", text: `Replicas set to ${replicas}` });
      onAction?.();
    } catch (e) {
      setMsg({ type: "err", text: e.message });
    } finally {
      setSaving(false);
    }
  }

  async function applyWorkload(mode) {
    try {
      await api.setWorkload(mode);
      setMsg({ type: "ok", text: `Workload → ${mode}` });
      onAction?.();
    } catch (e) {
      setMsg({ type: "err", text: e.message });
    }
  }

  async function handleReset() {
    if (!confirm("Reset all metrics and state?")) return;
    setResetting(true);
    try {
      await api.reset();
      setMsg({ type: "ok", text: "System reset complete" });
      onAction?.();
    } catch (e) {
      setMsg({ type: "err", text: e.message });
    } finally {
      setResetting(false);
    }
  }

  return (
    <ChartCard title="Manual Controls">
      {/* Replica slider */}
      <div className="space-y-2">
        <div className="flex justify-between items-center">
          <span className="text-xs text-muted">Replicas</span>
          <span className="font-mono text-accent font-bold text-lg">{replicas}</span>
        </div>
        <input
          type="range"
          min={1}
          max={8}
          value={replicas}
          onChange={(e) => setReplicas(Number(e.target.value))}
          className="w-full accent-accent"
        />
        <div className="flex justify-between text-xs text-muted">
          <span>1</span>
          <span>4</span>
          <span>8</span>
        </div>
        <button
          onClick={applyReplicas}
          disabled={saving}
          className="w-full py-2 rounded-lg bg-accent/20 hover:bg-accent/30 text-accent border border-accent/40 text-sm font-medium transition-colors disabled:opacity-50"
        >
          {saving ? "Applying…" : "Apply Replicas"}
        </button>
      </div>

      {/* Workload selector */}
      <div className="space-y-2 mt-2">
        <span className="text-xs text-muted">Workload Mode</span>
        <div className="grid grid-cols-3 gap-2">
          {WORKLOADS.map((w) => (
            <button
              key={w}
              onClick={() => applyWorkload(w)}
              className={`py-1.5 px-2 rounded-lg border text-xs font-medium transition-colors capitalize
                ${currentWorkload === w
                  ? WORKLOAD_COLORS[w]
                  : "bg-surface text-muted border-border hover:border-slate-500"
                }`}
            >
              {w}
            </button>
          ))}
        </div>
      </div>

      {/* Reset */}
      <button
        onClick={handleReset}
        disabled={resetting}
        className="w-full py-2 rounded-lg bg-danger/10 hover:bg-danger/20 text-danger border border-danger/30 text-sm font-medium transition-colors disabled:opacity-50 mt-1"
      >
        {resetting ? "Resetting…" : "Reset System"}
      </button>

      {/* Feedback */}
      {msg && (
        <p className={`text-xs text-center ${msg.type === "ok" ? "text-good" : "text-danger"}`}>
          {msg.text}
        </p>
      )}
    </ChartCard>
  );
}
