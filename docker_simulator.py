"""Docker/Kubernetes simulator — container lifecycle, HPA, and event logging.
No Docker or Kubernetes installation required."""

import argparse
import json
import os
import random
import time
from datetime import datetime
from typing import Optional

SCALING_STATE_FILE = "scaling_state.json"
EVENTS_FILE = "docker_events.json"
CONTAINERS_FILE = "containers.json"

COST_PER_REPLICA_PER_HOUR = 0.05   # USD
BASELINE_REPLICAS = 8              # always-on baseline for cost comparison


def _now() -> str:
    return datetime.utcnow().isoformat()


def _load_json(path: str, default) -> dict | list:
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _save_json(path: str, data) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def _log_event(event_type: str, message: str, replicas: Optional[int] = None) -> None:
    events: list = _load_json(EVENTS_FILE, [])
    entry = {"timestamp": _now(), "type": event_type, "message": message}
    if replicas is not None:
        entry["replicas"] = replicas
    events.append(entry)
    _save_json(EVENTS_FILE, events[-500:])   # keep last 500 events


def _get_desired_replicas() -> int:
    state = _load_json(SCALING_STATE_FILE, {"replicas": 2})
    return max(1, min(8, int(state.get("replicas", 2))))


def _get_containers() -> list:
    return _load_json(CONTAINERS_FILE, [])


def _save_containers(containers: list) -> None:
    _save_json(CONTAINERS_FILE, containers)


def _make_container(index: int) -> dict:
    return {
        "id": f"aiops-app-{index:03d}",
        "image": "aiops/web-app:latest",
        "status": "running",
        "started_at": _now(),
        "health": "healthy",
        "port": 5000 + index,
        "cpu_limit": "500m",
        "memory_limit": "512Mi",
    }


def cmd_up() -> None:
    """Bring up containers to match the desired replica count."""
    desired = _get_desired_replicas()
    containers = _get_containers()
    running = [c for c in containers if c["status"] == "running"]
    current = len(running)

    if current == desired:
        print(f"[docker] already at {desired} replicas — nothing to do")
        return

    if desired > current:
        print(f"[docker] scaling up: {current} → {desired}")
        for i in range(current, desired):
            print(f"[docker]   pulling image layer {random.randint(1, 5)}/5…")
            time.sleep(0.1)
            c = _make_container(i)
            running.append(c)
            _log_event("container_start", f"Started {c['id']}", desired)
            print(f"[docker]   started {c['id']} on :{c['port']}")
    else:
        print(f"[docker] scaling down: {current} → {desired}")
        to_stop = running[desired:]
        running = running[:desired]
        for c in to_stop:
            c["status"] = "stopped"
            c["stopped_at"] = _now()
            _log_event("container_stop", f"Stopped {c['id']}", desired)
            print(f"[docker]   stopped {c['id']}")

    _save_containers(running + [c for c in containers if c["status"] != "running"])
    print(f"[docker] done — {len(running)} container(s) running")


def cmd_ps() -> None:
    containers = [c for c in _get_containers() if c["status"] == "running"]
    desired = _get_desired_replicas()
    print(f"\n{'CONTAINER ID':<20} {'IMAGE':<28} {'STATUS':<12} {'PORT'}")
    print("-" * 72)
    for c in containers:
        print(f"{c['id']:<20} {c['image']:<28} {c['status']:<12} {c['port']}")
    print(f"\nRunning: {len(containers)}  Desired: {desired}")


def cmd_logs(tail: int = 20) -> None:
    events: list = _load_json(EVENTS_FILE, [])
    print(f"\n=== Last {tail} events ===")
    for e in events[-tail:]:
        rep = f"  replicas={e['replicas']}" if "replicas" in e else ""
        print(f"  {e['timestamp']}  [{e['type']:20s}]  {e['message']}{rep}")


def cmd_cost() -> None:
    """Print a cost comparison: always-max vs AI-scaled."""
    events: list = _load_json(EVENTS_FILE, [])
    if len(events) < 2:
        print("[docker] not enough events for cost report")
        return

    replica_samples = [e["replicas"] for e in events if "replicas" in e]
    if not replica_samples:
        print("[docker] no scaling events recorded yet")
        return

    avg_replicas = sum(replica_samples) / len(replica_samples)
    hours = len(replica_samples) / 60  # rough: 1 event/min

    baseline_cost = BASELINE_REPLICAS * COST_PER_REPLICA_PER_HOUR * max(hours, 1)
    ai_cost = avg_replicas * COST_PER_REPLICA_PER_HOUR * max(hours, 1)
    savings_pct = (1 - ai_cost / baseline_cost) * 100 if baseline_cost > 0 else 0

    print("\n=== Cost Report ===")
    print(f"  Observation window : {hours:.1f} hours")
    print(f"  Avg AI replicas    : {avg_replicas:.2f}")
    print(f"  Baseline replicas  : {BASELINE_REPLICAS} (always-max)")
    print(f"  Baseline cost      : ${baseline_cost:.4f}")
    print(f"  AI cost            : ${ai_cost:.4f}")
    print(f"  Savings            : {savings_pct:.1f}%")
    monthly = ai_cost / max(hours, 1) * 720
    print(f"  Est. monthly (AI)  : ${monthly:.2f}")


def run_hpa(poll_interval: int = 5) -> None:
    """Horizontal Pod Autoscaler loop — syncs containers to scaling_state.json."""
    print(f"[hpa] watching {SCALING_STATE_FILE} every {poll_interval}s — Ctrl+C to stop")
    last_replicas = -1
    try:
        while True:
            desired = _get_desired_replicas()
            containers = [c for c in _get_containers() if c["status"] == "running"]
            if desired != last_replicas or desired != len(containers):
                print(f"[hpa] reconcile — desired={desired} running={len(containers)}")
                cmd_up()
                last_replicas = desired
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        print("\n[hpa] stopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AIOps container orchestration simulator")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("up", help="Scale containers to desired replica count")
    sub.add_parser("ps", help="List running containers")
    logs_p = sub.add_parser("logs", help="Show event log")
    logs_p.add_argument("--tail", type=int, default=20)
    sub.add_parser("cost", help="Print cost comparison report")
    hpa_p = sub.add_parser("hpa", help="Run HPA reconciliation loop")
    hpa_p.add_argument("--interval", type=int, default=5)

    args = parser.parse_args()

    if args.cmd == "up":
        cmd_up()
    elif args.cmd == "ps":
        cmd_ps()
    elif args.cmd == "logs":
        cmd_logs(args.tail)
    elif args.cmd == "cost":
        cmd_cost()
    elif args.cmd == "hpa":
        run_hpa(args.interval)
    else:
        parser.print_help()
