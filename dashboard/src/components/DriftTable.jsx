import ChartCard from "./ChartCard";
import { fmt } from "../utils/format";

export default function DriftTable({ data = [] }) {
  const drifts = data.filter((r) => String(r.drift_detected).toLowerCase() === "true");

  if (!drifts.length) return null;

  return (
    <ChartCard title={`Concept Drift Events — ${drifts.length} detected`}>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-muted border-b border-border">
              <th className="text-left py-2 pr-4 font-medium">Time</th>
              <th className="text-right py-2 pr-4 font-medium">Actual CPU</th>
              <th className="text-right py-2 pr-4 font-medium">Predicted CPU</th>
              <th className="text-right py-2 font-medium">Replicas</th>
            </tr>
          </thead>
          <tbody>
            {drifts.slice(-8).map((r, i) => (
              <tr key={i} className="border-b border-border/50 hover:bg-surface/50">
                <td className="py-1.5 pr-4 font-mono text-muted">{fmt.time(r.timestamp)}</td>
                <td className="py-1.5 pr-4 text-right font-mono text-accent">{fmt.pct(r.cpu_actual)}</td>
                <td className="py-1.5 pr-4 text-right font-mono text-predict">{fmt.pct(r.cpu_predicted)}</td>
                <td className="py-1.5 text-right font-mono text-good">{r.replicas_after}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </ChartCard>
  );
}
