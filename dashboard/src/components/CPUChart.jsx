import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
  Legend,
} from "recharts";
import ChartCard from "./ChartCard";
import { fmt } from "../utils/format";

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-card border border-border rounded-lg p-3 text-xs space-y-1">
      <p className="text-muted">{label}</p>
      {payload.map((p) => (
        <p key={p.name} style={{ color: p.color }}>
          {p.name}: {fmt.pct(p.value)}
        </p>
      ))}
    </div>
  );
};

export default function CPUChart({ data = [] }) {
  const formatted = data.map((r) => ({
    time: fmt.time(r.timestamp),
    "Actual CPU": Number(r.cpu_actual) || null,
    "Predicted CPU": Number(r.cpu_predicted) || null,
    upper: Number(r.cpu_upper) || null,
    lower: Number(r.cpu_lower) || null,
  }));

  return (
    <ChartCard title="CPU — Actual vs Predicted">
      <ResponsiveContainer width="100%" height={260}>
        <ComposedChart data={formatted} margin={{ top: 4, right: 8, bottom: 0, left: -10 }}>
          <XAxis
            dataKey="time"
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            domain={[0, 100]}
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            tickFormatter={(v) => `${v}%`}
          />
          <Tooltip content={<CustomTooltip />} />
          <Legend
            wrapperStyle={{ fontSize: 11, color: "#9ca3af" }}
            iconType="circle"
            iconSize={8}
          />

          {/* 95% CI band */}
          <Area
            dataKey="upper"
            stroke="none"
            fill="#FF8A65"
            fillOpacity={0.12}
            legendType="none"
            name="95% CI"
            dot={false}
            activeDot={false}
          />
          <Area
            dataKey="lower"
            stroke="none"
            fill="#0f1117"
            fillOpacity={1}
            legendType="none"
            dot={false}
            activeDot={false}
          />

          <Line
            type="monotone"
            dataKey="Actual CPU"
            stroke="#4FC3F7"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <Line
            type="monotone"
            dataKey="Predicted CPU"
            stroke="#FF8A65"
            strokeWidth={2}
            strokeDasharray="5 3"
            dot={false}
            activeDot={{ r: 4 }}
          />

          <ReferenceLine
            y={75}
            stroke="#EF5350"
            strokeDasharray="4 2"
            label={{ value: "Scale-up 75%", fill: "#EF5350", fontSize: 10, position: "insideTopRight" }}
          />
          <ReferenceLine
            y={40}
            stroke="#66BB6A"
            strokeDasharray="4 2"
            label={{ value: "Scale-down 40%", fill: "#66BB6A", fontSize: 10, position: "insideBottomRight" }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
