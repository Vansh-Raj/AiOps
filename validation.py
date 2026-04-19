"""Statistical validation — MAE, RMSE, R², 95% CI, paired t-test, KS-test, cost report."""

import json
import os
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from scipy import stats

PREDICTOR_LOG = "predictor_log.csv"
METRICS_FILE = "metrics.csv"
REPORT_FILE = "validation_report.json"

COST_PER_REPLICA_PER_HOUR = 0.05
BASELINE_REPLICAS = 8


def _load_logs() -> pd.DataFrame:
    if not os.path.exists(PREDICTOR_LOG):
        raise FileNotFoundError(f"{PREDICTOR_LOG} not found — run predictor.py first")
    df = pd.read_csv(PREDICTOR_LOG)
    df = df.dropna(subset=["cpu_actual", "cpu_predicted"])
    df["cpu_actual"] = pd.to_numeric(df["cpu_actual"], errors="coerce")
    df["cpu_predicted"] = pd.to_numeric(df["cpu_predicted"], errors="coerce")
    return df.dropna(subset=["cpu_actual", "cpu_predicted"])


def _regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    errors = actual - predicted
    mae = float(np.mean(np.abs(errors)))
    mse = float(np.mean(errors ** 2))
    rmse = float(np.sqrt(mse))
    ss_res = float(np.sum(errors ** 2))
    ss_tot = float(np.sum((actual - np.mean(actual)) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0

    n = len(errors)
    se = np.std(errors, ddof=1) / np.sqrt(n)
    ci_95 = (float(np.mean(errors) - 1.96 * se), float(np.mean(errors) + 1.96 * se))

    return {
        "n_samples": n,
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "mean_error": round(float(np.mean(errors)), 4),
        "std_error": round(float(np.std(errors)), 4),
        "ci_95_lower": round(ci_95[0], 4),
        "ci_95_upper": round(ci_95[1], 4),
    }


def _paired_ttest(actual: np.ndarray, predicted: np.ndarray) -> dict:
    t_stat, p_val = stats.ttest_rel(actual, predicted)
    return {
        "t_statistic": round(float(t_stat), 4),
        "p_value": round(float(p_val), 6),
        "significant": bool(p_val < 0.05),
    }


def _ks_test(actual: np.ndarray, predicted: np.ndarray) -> dict:
    ks_stat, p_val = stats.ks_2samp(actual, predicted)
    return {
        "ks_statistic": round(float(ks_stat), 4),
        "p_value": round(float(p_val), 6),
        "distributions_differ": bool(p_val < 0.05),
    }


def _spearman(actual: np.ndarray, predicted: np.ndarray) -> dict:
    rho, p_val = stats.spearmanr(actual, predicted)
    return {
        "spearman_rho": round(float(rho), 4),
        "p_value": round(float(p_val), 6),
    }


def _anomaly_stats(df: pd.DataFrame) -> dict:
    if "anomaly" not in df.columns:
        return {}
    total = len(df)
    anomalies = int(df["anomaly"].astype(str).str.lower().isin(["true", "1"]).sum())
    return {"total_observations": total, "anomalies_detected": anomalies,
            "anomaly_rate_pct": round(anomalies / total * 100, 2)}


def _drift_stats(df: pd.DataFrame) -> dict:
    if "drift_detected" not in df.columns:
        return {}
    drifts = int(df["drift_detected"].astype(str).str.lower().isin(["true", "1"]).sum())
    return {"drift_events": drifts}


def _cost_report(df: pd.DataFrame) -> dict:
    if "replicas_after" not in df.columns:
        return {}
    replicas = pd.to_numeric(df["replicas_after"], errors="coerce").dropna()
    if replicas.empty:
        return {}
    avg_replicas = float(replicas.mean())
    # Each row ≈ 10s interval → hours
    hours = len(replicas) * 10 / 3600
    baseline_cost = BASELINE_REPLICAS * COST_PER_REPLICA_PER_HOUR * max(hours, 1/60)
    ai_cost = avg_replicas * COST_PER_REPLICA_PER_HOUR * max(hours, 1/60)
    savings_pct = (1 - ai_cost / baseline_cost) * 100 if baseline_cost > 0 else 0
    return {
        "avg_replicas_ai": round(avg_replicas, 2),
        "baseline_replicas": BASELINE_REPLICAS,
        "hours_observed": round(hours, 3),
        "baseline_cost_usd": round(baseline_cost, 6),
        "ai_cost_usd": round(ai_cost, 6),
        "savings_pct": round(savings_pct, 2),
        "est_monthly_ai_usd": round(ai_cost / max(hours, 1/60) * 720, 2),
        "est_monthly_baseline_usd": round(baseline_cost / max(hours, 1/60) * 720, 2),
    }


def _sla_report(df: pd.DataFrame) -> dict:
    if "cpu_actual" not in df.columns:
        return {}
    cpu = pd.to_numeric(df["cpu_actual"], errors="coerce").dropna()
    breaches = int((cpu > 85).sum())
    return {
        "total_ticks": len(cpu),
        "sla_breaches_cpu_gt85": breaches,
        "breach_rate_pct": round(breaches / len(cpu) * 100, 2) if len(cpu) else 0,
    }


def _rl_stats(df: pd.DataFrame) -> dict:
    if "rl_action" not in df.columns:
        return {}
    counts = df["rl_action"].value_counts().to_dict()
    return {"action_distribution": {str(k): int(v) for k, v in counts.items()}}


def validate() -> dict:
    df = _load_logs()

    actual = df["cpu_actual"].values
    predicted = df["cpu_predicted"].values

    print(f"[validation] {len(df)} prediction records loaded")

    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "regression": _regression_metrics(actual, predicted),
        "paired_ttest": _paired_ttest(actual, predicted),
        "ks_test": _ks_test(actual, predicted),
        "spearman": _spearman(actual, predicted),
        "anomaly": _anomaly_stats(df),
        "drift": _drift_stats(df),
        "cost": _cost_report(df),
        "sla": _sla_report(df),
        "rl": _rl_stats(df),
    }

    with open(REPORT_FILE, "w") as f:
        json.dump(report, f, indent=2)

    _print_report(report)
    print(f"\n[validation] full report saved to {REPORT_FILE}")
    return report


def _print_report(r: dict) -> None:
    reg = r["regression"]
    cost = r.get("cost", {})
    sla = r.get("sla", {})

    print("\n" + "=" * 55)
    print("  AIOps Statistical Validation Report")
    print("=" * 55)
    print(f"  Samples          : {reg['n_samples']}")
    print(f"  MAE              : {reg['mae']:.4f}%")
    print(f"  RMSE             : {reg['rmse']:.4f}%")
    print(f"  R²               : {reg['r2']:.4f}")
    print(f"  95% CI (error)   : [{reg['ci_95_lower']:.4f}, {reg['ci_95_upper']:.4f}]")

    tt = r.get("paired_ttest", {})
    print(f"\n  Paired t-test    : t={tt.get('t_statistic', 'N/A')}  p={tt.get('p_value', 'N/A')}")
    ks = r.get("ks_test", {})
    print(f"  KS test          : D={ks.get('ks_statistic', 'N/A')}  p={ks.get('p_value', 'N/A')}")
    sp = r.get("spearman", {})
    print(f"  Spearman ρ       : {sp.get('spearman_rho', 'N/A')}  p={sp.get('p_value', 'N/A')}")

    if cost:
        print(f"\n  Avg replicas (AI): {cost.get('avg_replicas_ai', 'N/A')}")
        print(f"  Cost savings     : {cost.get('savings_pct', 'N/A')}%")
        print(f"  Monthly AI cost  : ${cost.get('est_monthly_ai_usd', 'N/A')}")
        print(f"  Monthly baseline : ${cost.get('est_monthly_baseline_usd', 'N/A')}")

    if sla:
        print(f"\n  SLA breaches     : {sla.get('sla_breaches_cpu_gt85', 'N/A')} "
              f"({sla.get('breach_rate_pct', 'N/A')}%)")

    anom = r.get("anomaly", {})
    if anom:
        print(f"  Anomaly rate     : {anom.get('anomaly_rate_pct', 'N/A')}%")

    print("=" * 55)


if __name__ == "__main__":
    try:
        validate()
    except FileNotFoundError as e:
        print(f"[validation] error: {e}", file=sys.stderr)
        sys.exit(1)
