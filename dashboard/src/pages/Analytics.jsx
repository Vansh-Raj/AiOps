import { useState } from "react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import { costSavings, tailN, fmt } from "../utils/format";

import KPICard from "../components/KPICard";
import CPUChart from "../components/CPUChart";
import ReplicaChart from "../components/ReplicaChart";
import AnomalyChart from "../components/AnomalyChart";
import MemoryChart from "../components/MemoryChart";
import RLChart from "../components/RLChart";
import CostPanel from "../components/CostPanel";
import ScalingControl from "../components/ScalingControl";
import DriftTable from "../components/DriftTable";

const POLL_MS = 5000;
const WINDOW = 120;

export default function Analytics() {
  const [lastUpdate, setLastUpdate] = useState(null);

  const {
    data: health,
    error: healthErr,
    refetch: refetchHealth,
  } = usePolling(api.health, POLL_MS);

  const { data: rawMetrics, refetch: refetchMetrics } = usePolling(api.metrics, POLL_MS);
  const { data: rawPred, refetch: refetchPred } = usePolling(api.predictorLog, POLL_MS);

  function refetchAll() {
    refetchHealth();
    refetchMetrics();
    refetchPred();
    setLastUpdate(Date.now());
  }

  const metrics = tailN(rawMetrics, WINDOW);
  const pred = tailN(rawPred, WINDOW);
  const cost = costSavings(pred);

  // KPI values
  const lastMetric = metrics[metrics.length - 1];
  const prevMetric = metrics[metrics.length - 2];
  const lastPred = pred[pred.length - 1];

  const cpuTrend =
    lastMetric && prevMetric
      ? Number(lastMetric.cpu) - Number(prevMetric.cpu)
      : null;

  const anomalyCount = pred.filter(
    (r) => String(r.anomaly).toLowerCase() === "true"
  ).length;

  const driftCount = pred.filter(
    (r) => String(r.drift_detected).toLowerCase() === "true"
  ).length;

  return (
    <div className="flex flex-col">
      <main className="flex-1 p-6 space-y-6 max-w-[1600px] mx-auto w-full">
        {/* ── KPI Row ───────────────────────────────────────────────────── */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
          <KPICard
            label="CPU Usage"
            value={fmt.pct(lastMetric?.cpu)}
            color={Number(lastMetric?.cpu) > 75 ? "danger" : "accent"}
            trend={cpuTrend}
          />
          <KPICard
            label="Predicted CPU"
            value={fmt.pct(lastPred?.cpu_predicted)}
            color="predict"
            sub={lastPred ? `CI [${fmt.pct(lastPred.cpu_lower)}, ${fmt.pct(lastPred.cpu_upper)}]` : null}
          />
          <KPICard
            label="Memory"
            value={fmt.pct(lastMetric?.memory)}
            color="accent"
          />
          <KPICard
            label="Replicas"
            value={health?.replicas ?? "—"}
            color="good"
            sub="target [1 – 8]"
          />
          <KPICard
            label="Anomalies"
            value={anomalyCount}
            color={anomalyCount > 0 ? "warn" : "muted"}
            sub={`of ${pred.length} ticks`}
          />
          <KPICard
            label="Model R²"
            value={lastPred ? fmt.num(lastPred.model_r2, 3) : "—"}
            color={Number(lastPred?.model_r2) > 0.85 ? "good" : "warn"}
            sub={driftCount > 0 ? `${driftCount} drift events` : "no drift"}
          />
        </div>

        {/* ── Row 1: CPU chart (wide) + Controls ───────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
          <div className="lg:col-span-3">
            <CPUChart data={pred} />
          </div>
          <div className="lg:col-span-1">
            <ScalingControl
              currentReplicas={health?.replicas}
              currentWorkload={health?.workload}
              onAction={refetchAll}
            />
          </div>
        </div>

        {/* ── Row 2: Replica + Anomaly ──────────────────────────────────── */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <ReplicaChart data={pred} />
          <AnomalyChart data={pred} />
        </div>

        {/* ── Row 3: Memory + RL ────────────────────────────────────────── */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <MemoryChart data={metrics} />
          <RLChart data={pred} />
        </div>

        {/* ── Row 4: Cost panel ─────────────────────────────────────────── */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <CostPanel cost={cost} />

          {/* Snapshot stats */}
          <div className="bg-card border border-border rounded-xl p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-300 uppercase tracking-wider">
              System Snapshot
            </h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              {[
                ["Total ticks", pred.length],
                ["Anomaly rate", pred.length ? `${((anomalyCount / pred.length) * 100).toFixed(1)}%` : "—"],
                ["Drift events", driftCount],
                ["Avg replicas", cost?.avg ?? "—"],
                ["Last RL action", lastPred?.rl_action ?? "—"],
                ["Workload", health?.workload ?? "—"],
              ].map(([label, val]) => (
                <div key={label} className="bg-surface rounded-lg p-2">
                  <p className="text-muted">{label}</p>
                  <p className="font-mono text-accent font-medium mt-0.5 capitalize">{val}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* ── Row 5: Drift table (conditional) ─────────────────────────── */}
        <DriftTable data={pred} />
      </main>
    </div>
  );
}
