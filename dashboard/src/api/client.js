const BASE = (import.meta.env.VITE_API_BASE || "http://localhost:5000").replace(/\/$/, "");

// ngrok free tier shows an interstitial HTML page for browser requests.
// This header bypasses it so fetch gets actual JSON back.
const HEADERS = {
  "Content-Type": "application/json",
  "ngrok-skip-browser-warning": "true",
};

async function get(path) {
  const res = await fetch(`${BASE}${path}`, { headers: HEADERS });
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}

async function post(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: HEADERS,
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}

export const api = {
  health:       () => get("/health"),
  metrics:      () => get("/metrics"),
  predictorLog: () => get("/predictor-log"),
  replicas:     () => get("/replicas"),
  setReplicas:  (n)    => post("/replicas/set", { replicas: n }),
  setWorkload:  (mode) => post("/workload/set", { mode }),
  reset:        ()     => post("/reset", {}),
  chat:         (agentId, message) => post("/chat", { agent: agentId, message }),
};
