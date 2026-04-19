"""Traffic generator — simulates diverse workload patterns against the Flask app."""

import argparse
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor

import requests

BASE_URL = os.environ.get("APP_URL", "http://localhost:5000").rstrip("/")


def _hit(session: requests.Session) -> None:
    try:
        session.get(f"{BASE_URL}/process", timeout=5)
    except requests.RequestException:
        pass


def _set_workload(mode: str) -> None:
    try:
        requests.post(f"{BASE_URL}/workload/set", json={"mode": mode}, timeout=3)
        print(f"[traffic] workload → {mode}")
    except requests.RequestException as e:
        print(f"[traffic] could not set workload: {e}")


def run_normal(rps: int = 2, duration: int = 120) -> None:
    _set_workload("normal")
    print(f"[traffic] normal load — {rps} RPS for {duration}s")
    _steady(rps, duration)


def run_burst(duration: int = 120) -> None:
    """Alternates quiet and spike phases to stress the predictor."""
    phases = [
        ("idle",   8,  20),
        ("spike",  20, 15),
        ("normal", 4,  20),
        ("stress", 25, 15),
        ("idle",   5,  20),
        ("ramp",   10, 30),
    ]
    elapsed = 0
    for mode, rps, secs in phases:
        if elapsed >= duration:
            break
        _set_workload(mode)
        print(f"[traffic] burst phase: {mode} @ {rps} RPS for {secs}s")
        _steady(rps, min(secs, duration - elapsed))
        elapsed += secs


def run_ramp(start_rps: int = 1, end_rps: int = 20, duration: int = 120) -> None:
    _set_workload("ramp")
    print(f"[traffic] ramp {start_rps}→{end_rps} RPS over {duration}s")
    steps = duration // 5
    for i in range(steps):
        rps = int(start_rps + (end_rps - start_rps) * i / steps)
        _steady(rps, 5)


def run_continuous(rps: int = 5) -> None:
    _set_workload("normal")
    print(f"[traffic] continuous @ {rps} RPS — Ctrl+C to stop")
    with ThreadPoolExecutor(max_workers=min(rps * 2, 40)) as pool:
        session = requests.Session()
        try:
            while True:
                for _ in range(rps):
                    pool.submit(_hit, session)
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n[traffic] stopped")


def run_full(duration: int = 300) -> None:
    """Cycles through all patterns — good for a complete demo."""
    print(f"[traffic] full demo — {duration}s")
    run_ramp(1, 15, 60)
    run_burst(90)
    run_normal(3, 60)
    _set_workload("stress")
    _steady(18, 60)
    _set_workload("idle")
    _steady(2, 30)


def _steady(rps: int, duration: float) -> None:
    interval = 1.0 / max(rps, 1)
    end = time.time() + duration
    with ThreadPoolExecutor(max_workers=min(rps * 2, 40)) as pool:
        session = requests.Session()
        while time.time() < end:
            pool.submit(_hit, session)
            jitter = interval * random.uniform(0.8, 1.2)
            time.sleep(jitter)


def _wait_for_app(retries: int = 20) -> bool:
    for i in range(retries):
        try:
            requests.get(f"{BASE_URL}/health", timeout=2)
            print("[traffic] app is ready")
            return True
        except requests.RequestException:
            print(f"[traffic] waiting for app ({i+1}/{retries})…")
            time.sleep(1)
    print("[traffic] app never responded — aborting")
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AIOps traffic generator")
    parser.add_argument("--mode", choices=["normal", "burst", "ramp", "continuous", "full", "stress"],
                        default="normal")
    parser.add_argument("--rps", type=int, default=5, help="Requests per second (normal/continuous)")
    parser.add_argument("--duration", type=int, default=120, help="Duration in seconds")
    args = parser.parse_args()

    if not _wait_for_app():
        raise SystemExit(1)

    if args.mode == "normal":
        run_normal(args.rps, args.duration)
    elif args.mode == "burst":
        run_burst(args.duration)
    elif args.mode == "ramp":
        run_ramp(duration=args.duration)
    elif args.mode == "continuous":
        run_continuous(args.rps)
    elif args.mode == "stress":
        _set_workload("stress")
        _steady(args.rps, args.duration)
    elif args.mode == "full":
        run_full(args.duration)
