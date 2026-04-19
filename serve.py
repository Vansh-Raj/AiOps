"""
serve.py — starts Flask app + AI predictor + ngrok tunnel in one command.

Usage:
    python serve.py                        # default: predictor every 10s
    python serve.py --interval 5           # faster predictions
    python serve.py --no-rl               # rule-based scaling only
    python serve.py --token YOUR_TOKEN    # pass ngrok token inline
"""

import argparse
import os
import subprocess
import sys
import time
import signal
import threading
import requests

FLASK_PORT = 5000


def _wait_for_flask(timeout: int = 30) -> bool:
    print("[serve] waiting for Flask…")
    for _ in range(timeout):
        try:
            r = requests.get(f"http://localhost:{FLASK_PORT}/health", timeout=1)
            if r.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(1)
    return False


def _get_ngrok_url(timeout: int = 15) -> str | None:
    """Poll ngrok local API for the public tunnel URL."""
    for _ in range(timeout):
        try:
            tunnels = requests.get("http://localhost:4040/api/tunnels", timeout=2).json()
            for t in tunnels.get("tunnels", []):
                if t.get("proto") == "https":
                    return t["public_url"]
        except requests.RequestException:
            pass
        time.sleep(1)
    return None


def _stream(proc: subprocess.Popen, prefix: str, color: str) -> None:
    reset = "\033[0m"
    for line in proc.stdout:
        print(f"{color}[{prefix}]{reset} {line}", end="")


def main() -> None:
    parser = argparse.ArgumentParser(description="AIOps local server + ngrok")
    parser.add_argument("--interval", type=int, default=10,
                        help="Predictor interval in seconds (default 10)")
    parser.add_argument("--no-rl", action="store_true",
                        help="Rule-based scaling only — no Q-Learning")
    parser.add_argument("--token", default=os.environ.get("NGROK_AUTHTOKEN", ""),
                        help="ngrok auth token (or set NGROK_AUTHTOKEN env var)")
    args = parser.parse_args()

    procs: list[subprocess.Popen] = []

    def _cleanup(sig=None, frame=None):
        print("\n[serve] shutting down…")
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        print("[serve] all stopped")
        sys.exit(0)

    signal.signal(signal.SIGINT, _cleanup)
    signal.signal(signal.SIGTERM, _cleanup)

    # ── 1. Flask app ──────────────────────────────────────────────────────────
    print("\033[94m[serve]\033[0m starting Flask on port", FLASK_PORT)
    flask_proc = subprocess.Popen(
        [sys.executable, "app.py"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    procs.append(flask_proc)
    threading.Thread(target=_stream, args=(flask_proc, "flask", "\033[94m"), daemon=True).start()

    if not _wait_for_flask():
        print("[serve] Flask failed to start — aborting", file=sys.stderr)
        _cleanup()

    # ── 2. AI predictor ───────────────────────────────────────────────────────
    pred_cmd = [sys.executable, "predictor.py", "--interval", str(args.interval)]
    if args.no_rl:
        pred_cmd.append("--no-rl")

    print("\033[95m[serve]\033[0m starting predictor")
    pred_proc = subprocess.Popen(
        pred_cmd,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    procs.append(pred_proc)
    threading.Thread(target=_stream, args=(pred_proc, "predictor", "\033[95m"), daemon=True).start()

    # ── 3. ngrok tunnel ───────────────────────────────────────────────────────
    if args.token:
        subprocess.run(
            ["ngrok", "config", "add-authtoken", args.token],
            check=True, capture_output=True,
        )

    print("\033[96m[serve]\033[0m starting ngrok tunnel → port", FLASK_PORT)
    ngrok_proc = subprocess.Popen(
        ["ngrok", "http", str(FLASK_PORT), "--log", "stdout"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    procs.append(ngrok_proc)
    threading.Thread(target=_stream, args=(ngrok_proc, "ngrok", "\033[96m"), daemon=True).start()

    public_url = _get_ngrok_url()

    print()
    print("=" * 60)
    if public_url:
        print(f"  Public API  →  {public_url}")
        print(f"  Health      →  {public_url}/health")
        print(f"  Metrics     →  {public_url}/metrics")
        print()
        print("  Set this in your React dashboard .env.local:")
        print(f"  VITE_API_BASE={public_url}")
        print()
        print("  Load test from any machine:")
        print(f"  python traffic_generator.py --mode burst  (edit BASE_URL first)")
    else:
        print("  ngrok tunnel URL not found — check http://localhost:4040")
    print("=" * 60)
    print("  Press Ctrl+C to stop everything")
    print()

    # ── keep alive ────────────────────────────────────────────────────────────
    while True:
        for p in procs:
            if p.poll() is not None:
                print(f"[serve] a process exited unexpectedly (code {p.returncode})")
                _cleanup()
        time.sleep(2)


if __name__ == "__main__":
    main()
