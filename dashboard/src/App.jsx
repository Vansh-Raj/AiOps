import { BrowserRouter, Routes, Route } from "react-router-dom";
import Navbar from "./components/Navbar";
import Landing from "./pages/Landing";
import AgentChat from "./pages/AgentChat";
import Analytics from "./pages/Analytics";

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-surface text-slate-200 flex flex-col">
        <Navbar />
        <div className="flex-1">
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/agent/:agentId" element={<AgentChat />} />
            <Route path="/analytics" element={<Analytics />} />
          </Routes>
        </div>
        <footer className="text-center text-xs text-muted/40 py-3 border-t border-border font-mono">
          AIOps · Gemma 3 1B · EC2 Auto-Scaling · Railway · Ansible
        </footer>
      </div>
    </BrowserRouter>
  );
}
