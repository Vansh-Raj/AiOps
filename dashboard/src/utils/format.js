export const fmt = {
  pct: (v) => (v != null ? `${Number(v).toFixed(1)}%` : "—"),
  num: (v, d = 2) => (v != null ? Number(v).toFixed(d) : "—"),
  time: (iso) => {
    if (!iso) return "—";
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  },
};

export function costSavings(predLog) {
  if (!predLog?.length) return null;
  const replicas = predLog.map((r) => Number(r.replicas_after)).filter(Boolean);
  if (!replicas.length) return null;
  const avg = replicas.reduce((a, b) => a + b, 0) / replicas.length;
  const hours = (replicas.length * 10) / 3600;
  const rate = 0.05;
  const aiCost = avg * rate * Math.max(hours, 1 / 360);
  const baseCost = 8 * rate * Math.max(hours, 1 / 360);
  const savings = ((1 - aiCost / baseCost) * 100).toFixed(1);
  const monthly = ((aiCost / Math.max(hours, 1 / 360)) * 720).toFixed(2);
  const monthlyBase = ((baseCost / Math.max(hours, 1 / 360)) * 720).toFixed(2);
  return { avg: avg.toFixed(2), savings, monthly, monthlyBase };
}

export function tailN(arr, n) {
  if (!arr?.length) return [];
  return arr.slice(-n);
}
