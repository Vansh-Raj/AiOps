"""AI engine — Random Forest prediction, Isolation Forest anomaly detection,
Q-Learning autoscaler, ADWIN drift detection, and real Ansible-driven EC2 autoscaling."""

import argparse
import csv
import json
import os
import subprocess
import time
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd
import requests
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.model_selection import cross_val_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

METRICS_FILE       = os.environ.get("METRICS_FILE",        "metrics.csv")
PREDICTOR_LOG      = os.environ.get("PREDICTOR_LOG",       "predictor_log.csv")
SCALING_STATE_FILE = os.environ.get("SCALING_STATE_FILE",  "scaling_state.json")
APP_URL            = os.environ.get("APP_URL",              "http://localhost:5000")
ANSIBLE_DIR        = os.environ.get("ANSIBLE_DIR",         "ansible")

# Worker slots: 3 and 4 are on-demand, mapped to agents
WORKER_AGENT_MAP = {3: "devops", 4: "code"}
ACTIVE_WORKERS_FILE = os.environ.get("ACTIVE_WORKERS_FILE", "/tmp/aiops_active_workers.json")


def _load_active_workers() -> set:
    try:
        with open(ACTIVE_WORKERS_FILE) as f:
            return set(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def _save_active_workers(workers: set) -> None:
    with open(ACTIVE_WORKERS_FILE, "w") as f:
        json.dump(list(workers), f)


# Track which dynamic workers are currently running (persisted across restarts)
_active_workers: set[int] = _load_active_workers()


def _run_ansible(playbook: str, worker_id: int, agent: str) -> None:
    """Run an Ansible playbook in a background subprocess — non-blocking."""
    playbook_path = os.path.join(ANSIBLE_DIR, "playbooks", playbook)
    cmd = [
        "ansible-playbook", playbook_path,
        "-e", f"worker_id={worker_id}",
        "-e", f"agent={agent}",
    ]
    print(f"[predictor] ansible: {' '.join(cmd)}")
    try:
        # Fire and forget — Ansible can take minutes, predictor keeps running
        env = {
            **os.environ,
            "ANSIBLE_CONFIG": os.path.join(ANSIBLE_DIR, "ansible.cfg"),
        }
        subprocess.Popen(
            cmd,
            stdout=open(f"/tmp/ansible_worker_{worker_id}.log", "w"),
            stderr=subprocess.STDOUT,
            env=env,
        )
    except FileNotFoundError:
        print("[predictor] ansible-playbook not found — scaling logged but not executed")

LOG_HEADER = [
    "timestamp", "cpu_actual", "cpu_predicted", "cpu_lower", "cpu_upper",
    "anomaly", "anomaly_score", "replicas_before", "replicas_after",
    "rl_action", "drift_detected", "model_r2",
]

# ─── Scaling thresholds ────────────────────────────────────────────────────────
SCALE_UP_THRESHOLD = 55.0
SCALE_DOWN_THRESHOLD = 25.0
MIN_REPLICAS = 1
MAX_REPLICAS = 8

# ─── Q-Learning config ─────────────────────────────────────────────────────────
CPU_BUCKETS = 8          # 0-12.5, 12.5-25, …, 87.5-100
REPLICA_MAX = MAX_REPLICAS
N_STATES = CPU_BUCKETS * REPLICA_MAX   # 64 states
N_ACTIONS = 3                          # 0=scale_down, 1=hold, 2=scale_up
ACTIONS = ["scale_down", "hold", "scale_up"]

ALPHA = 0.10    # learning rate
GAMMA = 0.95    # discount factor
EPSILON_START = 0.30
EPSILON_MIN = 0.05
EPSILON_DECAY = 0.995


@dataclass
class ADWINDetector:
    """Sliding-window drift detector inspired by ADWIN."""
    window_size: int = 50
    z_threshold: float = 2.5
    _buffer: list = field(default_factory=list)
    _reference_mean: Optional[float] = None
    _reference_std: Optional[float] = None

    def update(self, value: float) -> bool:
        self._buffer.append(value)
        if len(self._buffer) > self.window_size:
            self._buffer.pop(0)

        if len(self._buffer) < 20:
            return False

        current_mean = np.mean(self._buffer)
        current_std = np.std(self._buffer) + 1e-6

        if self._reference_mean is None:
            self._reference_mean = current_mean
            self._reference_std = current_std
            return False

        z = abs(current_mean - self._reference_mean) / self._reference_std
        drift = z > self.z_threshold

        if drift:
            # Adapt reference to new distribution
            self._reference_mean = current_mean
            self._reference_std = current_std
            self._buffer.clear()

        return drift


class QLearningAgent:
    def __init__(self) -> None:
        self.q_table = np.zeros((N_STATES, N_ACTIONS))
        self.epsilon = EPSILON_START
        self.episode = 0

    def _state(self, cpu: float, replicas: int) -> int:
        cpu_bucket = min(int(cpu / (100 / CPU_BUCKETS)), CPU_BUCKETS - 1)
        rep_idx = min(replicas - 1, REPLICA_MAX - 1)
        return cpu_bucket * REPLICA_MAX + rep_idx

    def act(self, cpu: float, replicas: int) -> int:
        if np.random.random() < self.epsilon:
            return np.random.randint(N_ACTIONS)
        return int(np.argmax(self.q_table[self._state(cpu, replicas)]))

    def learn(self, cpu: float, replicas: int, action: int, reward: float,
              next_cpu: float, next_replicas: int) -> None:
        s = self._state(cpu, replicas)
        s2 = self._state(next_cpu, next_replicas)
        td_target = reward + GAMMA * np.max(self.q_table[s2])
        self.q_table[s, action] += ALPHA * (td_target - self.q_table[s, action])
        self.epsilon = max(EPSILON_MIN, self.epsilon * EPSILON_DECAY)
        self.episode += 1

    @staticmethod
    def reward(cpu: float, replicas: int) -> float:
        if cpu > 85:
            return -5.0  # SLA breach risk
        if cpu > 75:
            return -1.0  # approaching limit
        if cpu < 20 and replicas > 2:
            return -2.0  # over-provisioned
        if 40 <= cpu <= 75:
            return 2.0   # sweet spot
        return 0.5


class AIEngine:
    def __init__(self, use_rl: bool = True) -> None:
        self.use_rl = use_rl
        self.rf: Optional[RandomForestRegressor] = None
        self.iso: Optional[IsolationForest] = None
        self.scaler = StandardScaler()
        self.drift = ADWINDetector()
        self.rl = QLearningAgent()
        self.last_model_r2: float = 0.0
        self._prev_cpu: Optional[float] = None
        self._prev_replicas: Optional[int] = None
        self._prev_action: Optional[int] = None
        self._ensure_log_file()

    def _ensure_log_file(self) -> None:
        if not os.path.exists(PREDICTOR_LOG):
            with open(PREDICTOR_LOG, "w", newline="") as f:
                csv.DictWriter(f, fieldnames=LOG_HEADER).writeheader()

    def _load_metrics(self, min_rows: int = 20) -> Optional[pd.DataFrame]:
        if not os.path.exists(METRICS_FILE):
            return None
        df = pd.read_csv(METRICS_FILE)
        if len(df) < min_rows:
            return None
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    def _build_features(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in ["cpu", "response_time", "request_count"]:
            df[f"{col}_roll3"] = df[col].rolling(3, min_periods=1).mean()
            df[f"{col}_roll5"] = df[col].rolling(5, min_periods=1).mean()
            df[f"{col}_lag1"] = df[col].shift(1).fillna(df[col])
            df[f"{col}_lag2"] = df[col].shift(2).fillna(df[col])
        return df.fillna(0)

    def _feature_cols(self) -> list:
        base = ["cpu", "memory", "response_time", "request_count", "replicas"]
        derived = []
        for col in ["cpu", "response_time", "request_count"]:
            derived += [f"{col}_roll3", f"{col}_roll5", f"{col}_lag1", f"{col}_lag2"]
        return base + derived

    def train(self, df: pd.DataFrame) -> bool:
        df = self._build_features(df)
        feature_cols = self._feature_cols()
        available = [c for c in feature_cols if c in df.columns]

        X = df[available].values[:-1]
        y = df["cpu"].values[1:]

        if len(X) < 15:
            return False

        X_scaled = self.scaler.fit_transform(X)

        self.rf = RandomForestRegressor(
            n_estimators=100, max_depth=8, min_samples_leaf=2,
            random_state=42, n_jobs=-1
        )
        self.rf.fit(X_scaled, y)

        scores = cross_val_score(self.rf, X_scaled, y, cv=min(5, len(X) // 3),
                                 scoring="r2")
        self.last_model_r2 = float(np.mean(scores))

        self.iso = IsolationForest(contamination=0.10, random_state=42, n_jobs=-1)
        self.iso.fit(X_scaled)

        return True

    def predict(self, df: pd.DataFrame) -> dict:
        df = self._build_features(df)
        feature_cols = self._feature_cols()
        available = [c for c in feature_cols if c in df.columns]
        X_last = df[available].values[-1:].reshape(1, -1)
        X_scaled = self.scaler.transform(X_last)

        # RF prediction with 95% CI from tree variance
        tree_preds = np.array([t.predict(X_scaled)[0] for t in self.rf.estimators_])
        cpu_pred = float(np.mean(tree_preds))
        ci_half = 1.96 * float(np.std(tree_preds))

        # Anomaly
        anomaly_score = float(-self.iso.score_samples(X_scaled)[0])
        is_anomaly = bool(self.iso.predict(X_scaled)[0] == -1)

        # Drift
        drift = self.drift.update(float(df["cpu"].values[-1]))

        return {
            "cpu_predicted": round(cpu_pred, 2),
            "cpu_lower": round(max(0, cpu_pred - ci_half), 2),
            "cpu_upper": round(min(100, cpu_pred + ci_half), 2),
            "anomaly": is_anomaly,
            "anomaly_score": round(anomaly_score, 4),
            "drift_detected": drift,
        }

    def _rule_based_scale(self, cpu_pred: float, replicas: int) -> int:
        if cpu_pred > SCALE_UP_THRESHOLD:
            return min(replicas + 1, MAX_REPLICAS)
        if cpu_pred < SCALE_DOWN_THRESHOLD:
            return max(replicas - 1, MIN_REPLICAS)
        return replicas

    def _apply_rl_scale(self, cpu: float, replicas: int) -> tuple[int, int]:
        action = self.rl.act(cpu, replicas)

        if action == 2:
            new_replicas = min(replicas + 1, MAX_REPLICAS)
        elif action == 0:
            new_replicas = max(replicas - 1, MIN_REPLICAS)
        else:
            new_replicas = replicas

        if self._prev_cpu is not None and self._prev_action is not None:
            reward = QLearningAgent.reward(cpu, replicas)
            self.rl.learn(self._prev_cpu, self._prev_replicas, self._prev_action,
                          reward, cpu, replicas)

        self._prev_cpu = cpu
        self._prev_replicas = replicas
        self._prev_action = action

        return new_replicas, action

    def _get_replicas(self) -> int:
        try:
            with open(SCALING_STATE_FILE) as f:
                return int(json.load(f).get("replicas", 2))
        except (FileNotFoundError, json.JSONDecodeError):
            return 2

    def _set_replicas(self, n: int) -> None:
        """Write state file and trigger real Ansible EC2 scaling."""
        current = self._get_replicas()
        with open(SCALING_STATE_FILE, "w") as f:
            json.dump({"replicas": n, "updated_at": datetime.utcnow().isoformat()}, f)
        try:
            requests.post(f"{APP_URL}/replicas/set", json={"replicas": n}, timeout=2)
        except requests.RequestException:
            pass

        # Trigger real EC2 autoscaling via Ansible
        if n > current:
            self._ansible_scale_up(n)
        elif n < current:
            self._ansible_scale_down(n)

    def _ansible_scale_up(self, target_replicas: int) -> None:
        """Provision new EC2 worker(s) via Ansible."""
        for worker_id, agent in WORKER_AGENT_MAP.items():
            if worker_id not in _active_workers and len(_active_workers) + 2 < target_replicas:
                print(f"[predictor] scaling UP — provisioning worker {worker_id} ({agent})")
                _run_ansible("provision-worker.yml", worker_id=worker_id, agent=agent)
                _active_workers.add(worker_id)
                _save_active_workers(_active_workers)

    def _ansible_scale_down(self, target_replicas: int) -> None:
        """Terminate on-demand EC2 workers via Ansible."""
        for worker_id in sorted(_active_workers, reverse=True):
            if len(_active_workers) + 2 > target_replicas:
                agent = WORKER_AGENT_MAP[worker_id]
                print(f"[predictor] scaling DOWN — terminating worker {worker_id} ({agent})")
                _run_ansible("terminate-worker.yml", worker_id=worker_id, agent=agent)
                _active_workers.discard(worker_id)
                _save_active_workers(_active_workers)

    def _log(self, row: dict) -> None:
        with open(PREDICTOR_LOG, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=LOG_HEADER)
            writer.writerow({k: row.get(k, "") for k in LOG_HEADER})

    def step(self) -> Optional[dict]:
        df = self._load_metrics()
        if df is None:
            print("[predictor] waiting for enough metrics…")
            return None

        if not self.train(df):
            return None

        pred = self.predict(df)
        cpu_actual = float(df["cpu"].values[-1])
        replicas_before = self._get_replicas()

        if self.use_rl:
            replicas_after, action_idx = self._apply_rl_scale(pred["cpu_predicted"], replicas_before)
            rl_action = ACTIONS[action_idx]
        else:
            replicas_after = self._rule_based_scale(pred["cpu_predicted"], replicas_before)
            rl_action = "rule_based"

        if replicas_after != replicas_before:
            self._set_replicas(replicas_after)

        row = {
            "timestamp": datetime.utcnow().isoformat(),
            "cpu_actual": cpu_actual,
            "cpu_predicted": pred["cpu_predicted"],
            "cpu_lower": pred["cpu_lower"],
            "cpu_upper": pred["cpu_upper"],
            "anomaly": pred["anomaly"],
            "anomaly_score": pred["anomaly_score"],
            "replicas_before": replicas_before,
            "replicas_after": replicas_after,
            "rl_action": rl_action,
            "drift_detected": pred["drift_detected"],
            "model_r2": round(self.last_model_r2, 4),
        }
        self._log(row)

        status = (
            f"[predictor] CPU actual={cpu_actual:.1f}% pred={pred['cpu_predicted']:.1f}% "
            f"replicas={replicas_before}→{replicas_after} "
            f"anomaly={'YES' if pred['anomaly'] else 'no'} "
            f"drift={'YES' if pred['drift_detected'] else 'no'} "
            f"R²={self.last_model_r2:.3f} ε={self.rl.epsilon:.3f}"
        )
        print(status)
        return row


def run(interval: int = 10, use_rl: bool = True) -> None:
    print(f"[predictor] starting — interval={interval}s  RL={'on' if use_rl else 'off'}")
    engine = AIEngine(use_rl=use_rl)
    try:
        while True:
            engine.step()
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[predictor] stopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AIOps AI engine")
    parser.add_argument("--interval", type=int, default=10, help="Prediction interval in seconds")
    parser.add_argument("--no-rl", action="store_true", help="Use rule-based scaling only")
    args = parser.parse_args()
    run(args.interval, use_rl=not args.no_rl)
