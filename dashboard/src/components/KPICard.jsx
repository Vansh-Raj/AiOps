export default function KPICard({ label, value, sub, color = "accent", trend }) {
  const colors = {
    accent: "text-accent",
    good: "text-good",
    warn: "text-warn",
    danger: "text-danger",
    predict: "text-predict",
    muted: "text-muted",
  };

  const trendColor =
    trend > 0 ? "text-danger" : trend < 0 ? "text-good" : "text-muted";

  return (
    <div className="bg-card border border-border rounded-xl p-4 flex flex-col gap-1">
      <span className="text-xs text-muted uppercase tracking-widest">{label}</span>
      <div className="flex items-end gap-2">
        <span className={`text-2xl font-bold font-mono ${colors[color]}`}>
          {value ?? "—"}
        </span>
        {trend != null && (
          <span className={`text-sm font-mono mb-0.5 ${trendColor}`}>
            {trend > 0 ? "▲" : trend < 0 ? "▼" : "●"}{" "}
            {Math.abs(trend).toFixed(1)}%
          </span>
        )}
      </div>
      {sub && <span className="text-xs text-muted">{sub}</span>}
    </div>
  );
}
