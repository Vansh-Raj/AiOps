import ChartCard from "./ChartCard";

export default function CostPanel({ cost }) {
  if (!cost) {
    return (
      <ChartCard title="Cost Savings">
        <p className="text-muted text-sm">Waiting for enough data…</p>
      </ChartCard>
    );
  }

  const savingsPct = Number(cost.savings);
  const barColor =
    savingsPct >= 75 ? "#66BB6A" : savingsPct >= 50 ? "#FFA726" : "#EF5350";

  return (
    <ChartCard title="Cost Savings vs Always-Max">
      {/* Savings gauge bar */}
      <div className="space-y-1">
        <div className="flex justify-between text-xs text-muted">
          <span>0%</span>
          <span className="font-mono text-base font-bold" style={{ color: barColor }}>
            {cost.savings}% saved
          </span>
          <span>100%</span>
        </div>
        <div className="w-full bg-border rounded-full h-3">
          <div
            className="h-3 rounded-full transition-all duration-700"
            style={{ width: `${Math.min(savingsPct, 100)}%`, background: barColor }}
          />
        </div>
      </div>

      {/* Cost breakdown */}
      <div className="grid grid-cols-2 gap-3 mt-2">
        <div className="bg-surface rounded-lg p-3 text-center">
          <p className="text-xs text-muted">Monthly (AI)</p>
          <p className="text-lg font-bold font-mono text-good">${cost.monthly}</p>
        </div>
        <div className="bg-surface rounded-lg p-3 text-center">
          <p className="text-xs text-muted">Monthly (Baseline)</p>
          <p className="text-lg font-bold font-mono text-danger">${cost.monthlyBase}</p>
        </div>
      </div>

      <div className="text-xs text-muted text-center">
        Avg replicas: <span className="text-accent font-mono">{cost.avg}</span>
        {" "}vs baseline{" "}
        <span className="text-danger font-mono">8</span>
      </div>
    </ChartCard>
  );
}
