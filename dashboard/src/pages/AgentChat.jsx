import { useState, useRef, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Send, Bot, User, Loader2, ArrowLeft,
  BarChart2, Server, Code2, AlertCircle,
} from "lucide-react";
import { api } from "../api/client";

const AGENT_CONFIG = {
  analyst: {
    label: "Data Analyst",
    icon: BarChart2,
    color: "accent",
    border: "border-accent/30",
    iconBg: "bg-accent/10",
    iconColor: "text-accent",
    placeholder: "Paste your data or describe what you want to analyze…",
    greeting:
      "Hi! I'm your Data Analyst agent running on Gemma 3. Paste a CSV, share some numbers, or describe a dataset and I'll give you a full analysis with trends and insights.",
  },
  devops: {
    label: "DevOps Assistant",
    icon: Server,
    color: "good",
    border: "border-good/30",
    iconBg: "bg-good/10",
    iconColor: "text-good",
    placeholder: "Ask about scaling, deployments, infrastructure, errors…",
    greeting:
      "Hey! I'm your DevOps Assistant powered by Gemma 3. Ask me anything about your infrastructure — scaling decisions, deployment strategies, Ansible, Docker, load balancing, or what the AIOps metrics mean.",
  },
  code: {
    label: "Code Reviewer",
    icon: Code2,
    color: "predict",
    border: "border-predict/30",
    iconBg: "bg-predict/10",
    iconColor: "text-predict",
    placeholder: "Paste your code here for a review…",
    greeting:
      "Hello! I'm your Code Reviewer agent on Gemma 3. Paste any code snippet and I'll review it for bugs, performance issues, security vulnerabilities, and give you concrete improvement suggestions.",
  },
};

const COLOR_MAP = {
  accent:  { send: "bg-accent hover:bg-accent/80 text-surface",  dot: "bg-accent"  },
  good:    { send: "bg-good hover:bg-good/80 text-surface",      dot: "bg-good"    },
  predict: { send: "bg-predict hover:bg-predict/80 text-surface",dot: "bg-predict" },
};

function TypingIndicator({ color }) {
  return (
    <div className="flex items-end gap-3 mb-4">
      <div className="w-7 h-7 rounded-full bg-card border border-border flex items-center justify-center flex-shrink-0">
        <Bot size={13} className="text-muted" />
      </div>
      <div className="bg-card border border-border rounded-2xl rounded-bl-sm px-4 py-3">
        <div className="flex gap-1.5 items-center h-4">
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className={`w-1.5 h-1.5 rounded-full ${color} animate-bounce`}
              style={{ animationDelay: `${i * 0.15}s` }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}

function Message({ msg, agentColor, agentIcon: AgentIcon }) {
  const isUser = msg.role === "user";

  if (isUser) {
    return (
      <div className="flex items-end justify-end gap-3 mb-4">
        <div className="max-w-[75%] bg-accent/10 border border-accent/20 rounded-2xl rounded-br-sm px-4 py-3">
          <p className="text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">{msg.content}</p>
        </div>
        <div className="w-7 h-7 rounded-full bg-accent/20 border border-accent/30 flex items-center justify-center flex-shrink-0">
          <User size={13} className="text-accent" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-end gap-3 mb-4">
      <div className={`w-7 h-7 rounded-full bg-card border border-border flex items-center justify-center flex-shrink-0`}>
        <AgentIcon size={13} className={agentColor} />
      </div>
      <div className="max-w-[75%] bg-card border border-border rounded-2xl rounded-bl-sm px-4 py-3">
        {msg.error ? (
          <div className="flex items-center gap-2 text-danger text-sm">
            <AlertCircle size={14} />
            <span>{msg.content}</span>
          </div>
        ) : (
          <p className="text-sm text-slate-300 whitespace-pre-wrap leading-relaxed">{msg.content}</p>
        )}
        {msg.meta && (
          <p className="text-[10px] text-muted/50 font-mono mt-2 pt-2 border-t border-border">
            {msg.meta}
          </p>
        )}
      </div>
    </div>
  );
}

export default function AgentChat() {
  const { agentId } = useParams();
  const navigate = useNavigate();
  const config = AGENT_CONFIG[agentId];

  const [messages, setMessages] = useState([
    { role: "assistant", content: config?.greeting ?? "Hello!" },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  if (!config) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] text-muted">
        <AlertCircle size={40} className="mb-3 text-danger" />
        <p>Unknown agent: {agentId}</p>
      </div>
    );
  }

  const colors = COLOR_MAP[config.color];
  const Icon = config.icon;

  async function send() {
    const text = input.trim();
    if (!text || loading) return;

    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setLoading(true);

    try {
      const t0 = Date.now();
      const res = await api.chat(agentId, text);
      const elapsed = ((Date.now() - t0) / 1000).toFixed(1);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.response,
          meta: `Gemma 3 1B · ${elapsed}s · worker ${res.worker ?? "—"}`,
        },
      ]);
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Failed to reach agent: ${e.message}`, error: true },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="max-w-3xl mx-auto w-full px-4 py-6 flex flex-col h-[calc(100vh-56px)]">

      {/* Header */}
      <div className={`flex items-center gap-4 pb-4 mb-4 border-b ${config.border}`}>
        <button
          onClick={() => navigate("/")}
          className="p-2 rounded-lg hover:bg-surface text-muted hover:text-slate-300 transition-colors"
        >
          <ArrowLeft size={16} />
        </button>

        <div className={`w-10 h-10 rounded-xl ${config.iconBg} border ${config.border} flex items-center justify-center`}>
          <Icon size={18} className={config.iconColor} />
        </div>

        <div>
          <h1 className="font-bold text-slate-200">{config.label}</h1>
          <div className="flex items-center gap-1.5">
            <div className={`w-1.5 h-1.5 rounded-full ${colors.dot} animate-pulse`} />
            <span className="text-xs text-muted">Gemma 3 1B · EC2 Worker</span>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto pr-1 space-y-1">
        {messages.map((msg, i) => (
          <Message
            key={i}
            msg={msg}
            agentColor={config.iconColor}
            agentIcon={Icon}
          />
        ))}
        {loading && <TypingIndicator color={colors.dot} />}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className={`mt-4 bg-card border ${config.border} rounded-2xl p-3 flex gap-3 items-end`}>
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={config.placeholder}
          rows={1}
          className="flex-1 bg-transparent text-sm text-slate-200 placeholder-muted resize-none
            outline-none leading-relaxed max-h-40 overflow-y-auto"
          style={{ minHeight: "24px" }}
          onInput={(e) => {
            e.target.style.height = "auto";
            e.target.style.height = Math.min(e.target.scrollHeight, 160) + "px";
          }}
        />
        <button
          onClick={send}
          disabled={!input.trim() || loading}
          className={`p-2.5 rounded-xl ${colors.send} transition-all duration-200
            disabled:opacity-40 disabled:cursor-not-allowed flex-shrink-0`}
        >
          {loading
            ? <Loader2 size={16} className="animate-spin" />
            : <Send size={16} />
          }
        </button>
      </div>

      <p className="text-center text-[10px] text-muted/40 mt-2 font-mono">
        Enter to send · Shift+Enter for new line
      </p>
    </div>
  );
}
