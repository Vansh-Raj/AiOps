import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import ChartCard from "./ChartCard";
import { fmt } from "../utils/format";

export default function ReplicaChart({ data = [] }) {
  const formatted = data.map((r) => ({
    time: fmt.time(r.timestamp),
    Replicas: Number(r.replicas_after) || null,
  }));

  return (
    <ChartCard title="Replica Count">
      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={formatted} margin={{ top: 4, right: 8, bottom: 0, left: -10 }}>
          <defs>
            <linearGradient id="replicaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#66BB6A" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#66BB6A" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="time"
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            domain={[0, 9]}
            ticks={[0, 2, 4, 6, 8]}
            tick={{ fill: "#6b7280", fontSize: 10 }}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{ background: "#1a1d27", border: "1px solid #2a2d3e", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#6b7280" }}
            itemStyle={{ color: "#66BB6A" }}
          />
          <Area
            type="stepAfter"
            dataKey="Replicas"
            stroke="#66BB6A"
            strokeWidth={2}
            fill="url(#replicaGrad)"
            dot={false}
            activeDot={{ r: 4, fill: "#66BB6A" }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
