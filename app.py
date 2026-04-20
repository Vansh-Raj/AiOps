"""Flask web application — metrics source, request processor, and agent chat router."""

import csv
import json
import os
import random
import time
from collections import deque
from datetime import datetime
from threading import Lock

import psutil
import requests as _requests
from flask import Flask, jsonify, request
from flask.wrappers import Response

app = Flask(__name__)

# Handle CORS preflight (OPTIONS) and attach headers to every response
@app.before_request
def _handle_preflight():
    if request.method == "OPTIONS":
        res = app.make_default_options_response()
        res.headers["Access-Control-Allow-Origin"] = "*"
        res.headers["Access-Control-Allow-Headers"] = "Content-Type, ngrok-skip-browser-warning"
        res.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        res.headers["Access-Control-Max-Age"] = "3600"
        return res

@app.after_request
def _cors(response: Response) -> Response:
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, ngrok-skip-browser-warning"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response

METRICS_FILE = os.environ.get("METRICS_FILE", "metrics.csv")
SCALING_STATE_FILE = os.environ.get("SCALING_STATE_FILE", "scaling_state.json")
METRICS_HEADER = ["timestamp", "cpu", "memory", "response_time", "request_count", "replicas", "workload"]

_lock = Lock()
_request_count = 0
_workload = "normal"
_recent_response_times: deque = deque(maxlen=100)

WORKLOAD_PROFILES = {
    "normal":     {"cpu_base": 30, "cpu_noise": 10, "latency_base": 0.05},
    "spike":      {"cpu_base": 85, "cpu_noise": 10, "latency_base": 0.20},
    "ramp":       {"cpu_base": 55, "cpu_noise": 15, "latency_base": 0.10},
    "idle":       {"cpu_base": 10, "cpu_noise": 5,  "latency_base": 0.02},
    "stress":     {"cpu_base": 90, "cpu_noise": 8,  "latency_base": 0.35},
}


def _get_replicas() -> int:
    try:
        with open(SCALING_STATE_FILE) as f:
            return json.load(f).get("replicas", 2)
    except (FileNotFoundError, json.JSONDecodeError):
        return 2


def _set_replicas(n: int) -> None:
    with open(SCALING_STATE_FILE, "w") as f:
        json.dump({"replicas": n, "updated_at": datetime.utcnow().isoformat()}, f)


def _simulated_cpu() -> float:
    profile = WORKLOAD_PROFILES.get(_workload, WORKLOAD_PROFILES["normal"])
    real_cpu = psutil.cpu_percent(interval=None)
    sim_cpu = profile["cpu_base"] + random.gauss(0, profile["cpu_noise"])
    blended = 0.4 * real_cpu + 0.6 * sim_cpu
    replicas = _get_replicas()
    # More replicas → load spread → lower effective CPU
    effective = blended / max(replicas / 2, 1)
    return round(min(max(effective, 0), 100), 2)


def _append_metrics(row: dict) -> None:
    file_exists = os.path.exists(METRICS_FILE)
    with _lock:
        with open(METRICS_FILE, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=METRICS_HEADER)
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)


@app.route("/")
def index():
    return jsonify({"service": "AIOps Web App", "status": "running", "workload": _workload})


@app.route("/process")
def process():
    global _request_count
    t0 = time.perf_counter()

    # Simulate work proportional to workload
    profile = WORKLOAD_PROFILES.get(_workload, WORKLOAD_PROFILES["normal"])
    time.sleep(profile["latency_base"] * random.uniform(0.5, 1.5))

    elapsed = round(time.perf_counter() - t0, 4)
    _recent_response_times.append(elapsed)

    with _lock:
        _request_count += 1
        count_snapshot = _request_count

    row = {
        "timestamp": datetime.utcnow().isoformat(),
        "cpu": _simulated_cpu(),
        "memory": round(psutil.virtual_memory().percent, 2),
        "response_time": elapsed,
        "request_count": count_snapshot,
        "replicas": _get_replicas(),
        "workload": _workload,
    }
    _append_metrics(row)

    return jsonify({"processed": True, "response_time": elapsed, "request_id": count_snapshot})


@app.route("/metrics")
def metrics():
    if not os.path.exists(METRICS_FILE):
        return jsonify([])
    rows = []
    with open(METRICS_FILE) as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    return jsonify(rows[-100:])


@app.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "cpu": psutil.cpu_percent(interval=None),
        "memory": psutil.virtual_memory().percent,
        "replicas": _get_replicas(),
        "workload": _workload,
    })


@app.route("/replicas")
def get_replicas():
    return jsonify({"replicas": _get_replicas()})


@app.route("/replicas/set", methods=["POST"])
def set_replicas():
    data = request.get_json(force=True)
    n = int(data.get("replicas", 2))
    n = max(1, min(8, n))
    _set_replicas(n)
    return jsonify({"replicas": n, "status": "ok"})


@app.route("/workload/set", methods=["POST"])
def set_workload():
    global _workload
    data = request.get_json(force=True)
    mode = data.get("mode", "normal")
    if mode not in WORKLOAD_PROFILES:
        return jsonify({"error": f"Unknown mode. Choose from: {list(WORKLOAD_PROFILES)}"}), 400
    _workload = mode
    return jsonify({"workload": _workload, "status": "ok"})


@app.route("/predictor-log")
def predictor_log():
    log_file = os.environ.get("PREDICTOR_LOG", "predictor_log.csv")
    if not os.path.exists(log_file):
        return jsonify([])
    with open(log_file) as f:
        rows = list(csv.DictReader(f))
    return jsonify(rows[-200:])


@app.route("/reset", methods=["POST"])
def reset():
    global _request_count, _workload
    _request_count = 0
    _workload = "normal"
    _recent_response_times.clear()
    # Truncate metrics to header only — don't delete, predictor keeps file handle
    if os.path.exists(METRICS_FILE):
        with open(METRICS_FILE, "w", newline="") as f:
            csv.writer(f).writerow(["timestamp", "cpu", "memory", "response_time", "request_count", "replicas"])
    _set_replicas(2)
    return jsonify({"status": "reset complete"})


# ─── Worker registry ──────────────────────────────────────────────────────────
# Maps agent id → list of worker base URLs (Ansible updates this file on scale)
WORKERS_FILE = os.environ.get("WORKERS_FILE", "workers.json")

AGENT_DEFAULTS = {
    "analyst": [os.environ.get("ANALYST_URL", "http://localhost:6001")],
    "devops":  [os.environ.get("DEVOPS_URL",  "http://localhost:6002")],
    "code":    [os.environ.get("CODE_URL",    "http://localhost:6003")],
}

# Round-robin counters per agent
_rr: dict[str, int] = {"analyst": 0, "devops": 0, "code": 0}
_rr_lock = Lock()


def _load_workers() -> dict:
    try:
        with open(WORKERS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return AGENT_DEFAULTS


def _pick_worker(agent: str) -> str | None:
    workers = _load_workers()
    pool = workers.get(agent, [])
    if not pool:
        return None
    with _rr_lock:
        idx = _rr[agent] % len(pool)
        _rr[agent] = (idx + 1) % len(pool)
    return pool[idx]


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    agent   = data.get("agent", "").strip()
    message = data.get("message", "").strip()

    if agent not in ("analyst", "devops", "code"):
        return jsonify({"error": f"Unknown agent: {agent}"}), 400
    if not message:
        return jsonify({"error": "message is required"}), 400

    worker_url = _pick_worker(agent)
    if not worker_url:
        return jsonify({"error": f"No workers available for agent: {agent}"}), 503

    try:
        resp = _requests.post(
            f"{worker_url}/chat",
            json={"message": message},
            timeout=130,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        return jsonify(resp.json())
    except _requests.Timeout:
        return jsonify({"error": "Worker timed out — Gemma may still be loading"}), 504
    except _requests.RequestException as e:
        return jsonify({"error": f"Worker unreachable: {e}"}), 502


@app.route("/workers")
def list_workers():
    workers = _load_workers()
    result = {}
    for agent, urls in workers.items():
        statuses = []
        for url in urls:
            try:
                r = _requests.get(f"{url}/health", timeout=3)
                statuses.append({**r.json(), "url": url, "reachable": True})
            except Exception:
                statuses.append({"url": url, "reachable": False})
        result[agent] = statuses
    return jsonify(result)


@app.route("/workers/register", methods=["POST"])
def register_worker():
    """Ansible calls this after provisioning a new worker."""
    data = request.get_json(force=True)
    agent = data.get("agent")
    url   = data.get("url")
    if not agent or not url:
        return jsonify({"error": "agent and url required"}), 400

    workers = _load_workers()
    if url not in workers.get(agent, []):
        workers.setdefault(agent, []).append(url)
        with open(WORKERS_FILE, "w") as f:
            json.dump(workers, f, indent=2)

    return jsonify({"status": "registered", "agent": agent, "url": url})


@app.route("/workers/deregister", methods=["POST"])
def deregister_worker():
    """Ansible calls this before terminating a worker."""
    data = request.get_json(force=True)
    agent = data.get("agent")
    url   = data.get("url")
    if not agent or not url:
        return jsonify({"error": "agent and url required"}), 400

    workers = _load_workers()
    workers[agent] = [u for u in workers.get(agent, []) if u != url]
    with open(WORKERS_FILE, "w") as f:
        json.dump(workers, f, indent=2)

    return jsonify({"status": "deregistered", "agent": agent, "url": url})


if __name__ == "__main__":
    if not os.path.exists(SCALING_STATE_FILE):
        _set_replicas(2)
    app.run(host="0.0.0.0", port=5000, debug=False)
