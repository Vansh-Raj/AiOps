import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Scatter,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import ChartCard from "./ChartCard";
import { fmt } from "../utils/format";

export default function AnomalyChart({ data = [] }) {
  const formatted = data.map((r) => {
    const isAnomaly = String(r.anomaly).toLowerCase() === "true";
    return {
      time: fmt.time(r.timestamp),
      score: Number(r.anomaly_score) || 0,
      anomaly: isAnomaly ? Number(r.anomaly_score) : null,
    };
  });

  return (
    <ChartCard title="Anomaly Score">
      <ResponsiveContainer width="100%" height={200}>
        <ComposedChart data={formatted} margin={{ top: 4, right: 8, bottom: 0, left: -10 }}>
          <XAxis
            dataKey="time"
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis tick={{ fill: "#6b7280", fontSize: 10 }} tickLine={false} />
          <Tooltip
            contentStyle={{ background: "#1a1d27", border: "1px solid #2a2d3e", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#6b7280" }}
            itemStyle={{ color: "#CE93D8" }}
          />
          <Line
            type="monotone"
            dataKey="score"
            stroke="#CE93D8"
            strokeWidth={1.5}
            dot={false}
            name="Score"
          />
          <Scatter
            dataKey="anomaly"
            fill="#EF5350"
            name="Anomaly"
            shape={(props) => {
              const { cx, cy } = props;
              if (cy == null || isNaN(cy)) return null;
              return <circle cx={cx} cy={cy} r={5} fill="#EF5350" opacity={0.9} />;
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
      <p className="text-xs text-muted">
        Red dots = anomaly detected by Isolation Forest
      </p>
    </ChartCard>
  );
}
