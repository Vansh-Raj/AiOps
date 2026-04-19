"""Master launcher — starts all AIOps components in the correct order."""

import argparse
import subprocess
import sys
import time
from pathlib import Path

import requests

COMPONENTS = {
    "app":       ["python", "app.py"],
    "hpa":       ["python", "docker_simulator.py", "hpa", "--interval", "5"],
    "traffic":   ["python", "traffic_generator.py", "--mode", "full", "--duration", "600"],
    "predictor": ["python", "predictor.py", "--interval", "10"],
    "dashboard": ["streamlit", "run", "dashboard.py", "--server.port", "8501",
                  "--server.headless", "true"],
}

COLORS = {
    "app":       "\033[94m",   # blue
    "hpa":       "\033[93m",   # yellow
    "traffic":   "\033[92m",   # green
    "predictor": "\033[95m",   # magenta
    "dashboard": "\033[96m",   # cyan
    "reset":     "\033[0m",
}


def _color(name: str, text: str) -> str:
    c = COLORS.get(name, "")
    return f"{c}[{name}]{COLORS['reset']} {text}"


def _wait_for_flask(url: str = "http://localhost:5000/health", retries: int = 30) -> bool:
    print(_color("start", f"waiting for Flask at {url}…"))
    for i in range(retries):
        try:
            r = requests.get(url, timeout=2)
            if r.status_code == 200:
                print(_color("start", "Flask is up ✓"))
                return True
        except requests.RequestException:
            pass
        time.sleep(1)
    print(_color("start", "Flask did not start in time"), file=sys.stderr)
    return False


def launch(name: str, cmd: list) -> subprocess.Popen:
    print(_color(name, f"starting: {' '.join(cmd)}"))
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    return proc


def stream_output(procs: dict) -> None:
    """Print prefixed output from all child processes."""
    import select

    fds = {p.stdout.fileno(): name for name, p in procs.items() if p.stdout}
    fd_to_proc = {p.stdout.fileno(): p for p in procs.values() if p.stdout}

    while fds:
        try:
            readable, _, _ = select.select(list(fds.keys()), [], [], 0.5)
        except (ValueError, OSError):
            break

        for fd in readable:
            name = fds[fd]
            proc = fd_to_proc[fd]
            line = proc.stdout.readline()
            if line:
                print(_color(name, line.rstrip()))
            elif proc.poll() is not None:
                print(_color(name, f"process exited with code {proc.returncode}"))
                fds.pop(fd, None)


def main(traffic_mode: str = "full", predictor_interval: int = 10, no_rl: bool = False) -> None:
    root = Path(__file__).parent
    import os; os.chdir(root)

    procs: dict[str, subprocess.Popen] = {}

    # Override traffic mode
    traffic_cmd = ["python", "traffic_generator.py", "--mode", traffic_mode, "--duration", "3600"]
    predictor_cmd = ["python", "predictor.py", "--interval", str(predictor_interval)]
    if no_rl:
        predictor_cmd.append("--no-rl")

    try:
        # 1. Flask app first
        procs["app"] = launch("app", COMPONENTS["app"])
        if not _wait_for_flask():
            raise RuntimeError("Flask failed to start")

        # 2. HPA simulator
        procs["hpa"] = launch("hpa", COMPONENTS["hpa"])
        time.sleep(1)

        # 3. Traffic generator
        procs["traffic"] = launch("traffic", traffic_cmd)

        # 4. AI predictor
        procs["predictor"] = launch("predictor", predictor_cmd)

        # 5. Streamlit dashboard
        procs["dashboard"] = launch("dashboard", COMPONENTS["dashboard"])

        print("\n" + "=" * 60)
        print("  AIOps system is running")
        print("  Dashboard → http://localhost:8501")
        print("  API       → http://localhost:5000")
        print("  Press Ctrl+C to stop all components")
        print("=" * 60 + "\n")

        stream_output(procs)

    except KeyboardInterrupt:
        print("\n[start] shutting down…")
    finally:
        for name, proc in procs.items():
            if proc.poll() is None:
                print(_color(name, "terminating…"))
                proc.terminate()
        for name, proc in procs.items():
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        print("[start] all components stopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AIOps master launcher")
    parser.add_argument("--traffic", default="full",
                        choices=["normal", "burst", "ramp", "continuous", "stress", "full"])
    parser.add_argument("--interval", type=int, default=10,
                        help="Predictor interval in seconds")
    parser.add_argument("--no-rl", action="store_true", help="Rule-based scaling only")
    args = parser.parse_args()
    main(args.traffic, args.interval, args.no_rl)
