import { useNavigate } from "react-router-dom";
import {
  BarChart2,
  Server,
  Code2,
  ShieldCheck,
  ArrowRight,
  Activity,
  Cpu,
  Zap,
} from "lucide-react";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api/client";
import { fmt } from "../utils/format";

const AGENTS = [
  {
    id: "analyst",
    label: "Data Analyst",
    description:
      "Upload or describe your data. Get instant statistical summaries, trend analysis, and actionable insights powered by Gemma 3.",
    icon: BarChart2,
    color: "accent",
    gradient: "from-accent/20 to-accent/5",
    border: "border-accent/30",
    hover: "hover:border-accent/60",
    tag: "Analysis · Insights · Trends",
    route: "/agent/analyst",
  },
  {
    id: "devops",
    label: "DevOps Assistant",
    description:
      "Ask anything about your infrastructure. Get real-time scaling advice, deployment guidance, and system health explanations.",
    icon: Server,
    color: "good",
    gradient: "from-good/20 to-good/5",
    border: "border-good/30",
    hover: "hover:border-good/60",
    tag: "Infrastructure · Scaling · Ops",
    route: "/agent/devops",
  },
  {
    id: "code",
    label: "Code Reviewer",
    description:
      "Paste any code snippet. Get a detailed review covering bugs, performance issues, security vulnerabilities, and best practices.",
    icon: Code2,
    color: "predict",
    gradient: "from-predict/20 to-predict/5",
    border: "border-predict/30",
    hover: "hover:border-predict/60",
    tag: "Review · Security · Refactor",
    route: "/agent/code",
  },
  {
    id: "analytics",
    label: "Admin Analytics",
    description:
      "Live infrastructure monitoring dashboard. View CPU load, replica scaling decisions, anomaly detection, and real cost savings.",
    icon: ShieldCheck,
    color: "warn",
    gradient: "from-warn/20 to-warn/5",
    border: "border-warn/30",
    hover: "hover:border-warn/60",
    tag: "Monitoring · AIOps · Metrics",
    route: "/analytics",
    admin: true,
  },
];

const COLOR_MAP = {
  accent: { text: "text-accent", bg: "bg-accent/10", icon: "text-accent" },
  good:   { text: "text-good",   bg: "bg-good/10",   icon: "text-good"   },
  predict:{ text: "text-predict",bg: "bg-predict/10", icon: "text-predict"},
  warn:   { text: "text-warn",   bg: "bg-warn/10",   icon: "text-warn"   },
};

function AgentCard({ agent }) {
  const navigate = useNavigate();
  const c = COLOR_MAP[agent.color];
  const Icon = agent.icon;

  return (
    <button
      onClick={() => navigate(agent.route)}
      className={`group relative w-full text-left bg-card border ${agent.border} ${agent.hover}
        rounded-2xl p-6 transition-all duration-300 hover:scale-[1.02] hover:shadow-2xl
        hover:shadow-black/40 cursor-pointer`}
    >
      {/* Gradient top bar */}
      <div className={`absolute inset-x-0 top-0 h-px bg-gradient-to-r ${agent.gradient} rounded-t-2xl`} />

      {/* Admin badge */}
      {agent.admin && (
        <span className="absolute top-4 right-4 text-[10px] font-bold uppercase tracking-widest
          bg-warn/20 text-warn border border-warn/30 px-2 py-0.5 rounded-full">
          Admin
        </span>
      )}

      {/* Icon */}
      <div className={`w-12 h-12 rounded-xl ${c.bg} border ${agent.border} flex items-center justify-center mb-4`}>
        <Icon size={22} className={c.icon} />
      </div>

      {/* Content */}
      <h2 className={`text-lg font-bold ${c.text} mb-2`}>{agent.label}</h2>
      <p className="text-sm text-muted leading-relaxed mb-4">{agent.description}</p>

      {/* Tag */}
      <p className="text-[11px] text-muted/60 font-mono mb-4">{agent.tag}</p>

      {/* CTA */}
      <div className={`flex items-center gap-2 text-sm font-medium ${c.text}
        group-hover:gap-3 transition-all duration-200`}>
        {agent.admin ? "Open Dashboard" : "Start Chat"}
        <ArrowRight size={15} />
      </div>
    </button>
  );
}

function StatPill({ icon: Icon, label, value, color }) {
  return (
    <div className="flex items-center gap-2 bg-card border border-border rounded-full px-4 py-2">
      <Icon size={13} className={color} />
      <span className="text-xs text-muted">{label}</span>
      <span className={`text-xs font-mono font-bold ${color}`}>{value}</span>
    </div>
  );
}

export default function Landing() {
  const { data: health } = usePolling(api.health, 5000);

  return (
    <div className="min-h-[calc(100vh-56px)] flex flex-col">

      {/* Hero */}
      <section className="flex flex-col items-center justify-center text-center px-6 py-20 relative">
        {/* Background glow */}
        <div className="absolute inset-0 bg-gradient-radial from-accent/5 via-transparent to-transparent pointer-events-none" />

        <div className="inline-flex items-center gap-2 bg-accent/10 border border-accent/30
          rounded-full px-4 py-1.5 text-xs text-accent font-medium mb-6">
          <Zap size={12} />
          AI-Powered Infrastructure Management
        </div>

        <h1 className="text-4xl md:text-6xl font-bold text-slate-100 mb-4 leading-tight">
          Intelligent Cloud
          <span className="text-accent"> Operations</span>
        </h1>

        <p className="text-slate-400 text-lg max-w-xl mb-8 leading-relaxed">
          Three AI agents powered by Gemma 3, auto-scaled across EC2 workers,
          monitored in real time by our AIOps engine.
        </p>

        {/* Live stats */}
        {health && (
          <div className="flex flex-wrap items-center justify-center gap-3">
            <StatPill
              icon={Cpu}
              label="CPU"
              value={fmt.pct(health.cpu)}
              color={Number(health.cpu) > 75 ? "text-danger" : "text-accent"}
            />
            <StatPill
              icon={Activity}
              label="Replicas"
              value={health.replicas}
              color="text-good"
            />
            <StatPill
              icon={Server}
              label="Workload"
              value={health.workload}
              color="text-warn"
            />
          </div>
        )}
      </section>

      {/* Cards */}
      <section className="flex-1 max-w-[1200px] mx-auto w-full px-6 pb-16">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {AGENTS.map((agent) => (
            <AgentCard key={agent.id} agent={agent} />
          ))}
        </div>

        {/* Footer note */}
        <p className="text-center text-xs text-muted/50 mt-10 font-mono">
          Gemma 3 1B · Ollama · EC2 Auto-Scaling · Ansible · Railway · Nginx
        </p>
      </section>
    </div>
  );
}
