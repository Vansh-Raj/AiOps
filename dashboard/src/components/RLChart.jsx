import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from "recharts";
import ChartCard from "./ChartCard";
import { fmt } from "../utils/format";

const ACTION_COLOR = { scale_up: "#66BB6A", hold: "#FFA726", scale_down: "#EF5350", rule_based: "#9ca3af" };
const ACTION_VAL = { scale_up: 1, hold: 0, scale_down: -1, rule_based: 0 };

export default function RLChart({ data = [] }) {
  const formatted = data.map((r) => ({
    time: fmt.time(r.timestamp),
    action: ACTION_VAL[r.rl_action] ?? 0,
    r2: Number(r.model_r2) || null,
    actionLabel: r.rl_action,
  }));

  return (
    <ChartCard title="RL Agent — Actions & Model Quality">
      <ResponsiveContainer width="100%" height={200}>
        <ComposedChart data={formatted} margin={{ top: 4, right: 16, bottom: 0, left: -10 }}>
          <XAxis
            dataKey="time"
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            yAxisId="action"
            domain={[-1.5, 1.5]}
            ticks={[-1, 0, 1]}
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            tickFormatter={(v) => (v === 1 ? "↑" : v === -1 ? "↓" : "–")}
          />
          <YAxis
            yAxisId="r2"
            orientation="right"
            domain={[0, 1]}
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            tickFormatter={(v) => v.toFixed(1)}
          />
          <Tooltip
            contentStyle={{ background: "#1a1d27", border: "1px solid #2a2d3e", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#6b7280" }}
            formatter={(v, name) =>
              name === "R²" ? Number(v).toFixed(3) : v === 1 ? "Scale Up" : v === -1 ? "Scale Down" : "Hold"
            }
          />
          <Legend wrapperStyle={{ fontSize: 11, color: "#9ca3af" }} iconSize={8} />
          <Bar
            yAxisId="action"
            dataKey="action"
            name="RL Action"
            fill="#4FC3F7"
            opacity={0.7}
            radius={[2, 2, 0, 0]}
            maxBarSize={8}
          />
          <Line
            yAxisId="r2"
            type="monotone"
            dataKey="r2"
            name="R²"
            stroke="#FFD54F"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 3 }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
