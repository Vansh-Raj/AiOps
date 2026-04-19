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

export default function MemoryChart({ data = [] }) {
  const formatted = data.map((r) => ({
    time: fmt.time(r.timestamp),
    "Memory %": Number(r.memory) || null,
  }));

  return (
    <ChartCard title="Memory Usage">
      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={formatted} margin={{ top: 4, right: 8, bottom: 0, left: -10 }}>
          <defs>
            <linearGradient id="memGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#80DEEA" stopOpacity={0.35} />
              <stop offset="95%" stopColor="#80DEEA" stopOpacity={0.02} />
            </linearGradient>
          </defs>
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
          <Tooltip
            contentStyle={{ background: "#1a1d27", border: "1px solid #2a2d3e", borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: "#6b7280" }}
            itemStyle={{ color: "#80DEEA" }}
            formatter={(v) => fmt.pct(v)}
          />
          <Area
            type="monotone"
            dataKey="Memory %"
            stroke="#80DEEA"
            strokeWidth={2}
            fill="url(#memGrad)"
            dot={false}
            activeDot={{ r: 4 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
