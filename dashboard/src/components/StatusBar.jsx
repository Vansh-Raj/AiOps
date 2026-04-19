import { Activity, Wifi, WifiOff, RefreshCw } from "lucide-react";

export default function StatusBar({ health, error, lastUpdate, onRefresh }) {
  const connected = !error && health;

  return (
    <div className="flex items-center justify-between px-6 py-2 bg-card border-b border-border text-xs text-muted">
      <div className="flex items-center gap-2">
        <Activity size={13} className="text-accent" />
        <span className="font-semibold text-slate-300">AIOps</span>
        <span className="text-border">|</span>
        <span>Intelligent Cloud Resource Management</span>
      </div>

      <div className="flex items-center gap-4">
        {health && (
          <>
            <span>
              CPU:{" "}
              <span className="font-mono text-accent">{Number(health.cpu).toFixed(1)}%</span>
            </span>
            <span>
              Mem:{" "}
              <span className="font-mono text-accent">{Number(health.memory).toFixed(1)}%</span>
            </span>
            <span>
              Workload:{" "}
              <span className="font-mono text-warn capitalize">{health.workload}</span>
            </span>
          </>
        )}

        <div className={`flex items-center gap-1 ${connected ? "text-good" : "text-danger"}`}>
          {connected ? <Wifi size={12} /> : <WifiOff size={12} />}
          <span>{connected ? "connected" : error ?? "disconnected"}</span>
        </div>

        {lastUpdate && (
          <span className="text-border">
            updated {new Date(lastUpdate).toLocaleTimeString()}
          </span>
        )}

        <button onClick={onRefresh} className="hover:text-slate-300 transition-colors">
          <RefreshCw size={12} />
        </button>
      </div>
    </div>
  );
}
