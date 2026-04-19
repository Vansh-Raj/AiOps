"""Streamlit real-time dashboard — CPU, predictions, anomalies, cost savings, RL curve."""

import json
import os
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

METRICS_FILE = "metrics.csv"
PREDICTOR_LOG = "predictor_log.csv"
SCALING_STATE_FILE = "scaling_state.json"
REFRESH_INTERVAL = 5   # seconds

st.set_page_config(
    page_title="AIOps Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── helpers ──────────────────────────────────────────────────────────────────

def _load_metrics(n: int = 200) -> pd.DataFrame:
    if not os.path.exists(METRICS_FILE):
        return pd.DataFrame()
    try:
        df = pd.read_csv(METRICS_FILE)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df.sort_values("timestamp").tail(n).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()


def _load_pred_log(n: int = 200) -> pd.DataFrame:
    if not os.path.exists(PREDICTOR_LOG):
        return pd.DataFrame()
    try:
        df = pd.read_csv(PREDICTOR_LOG)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        for col in ["cpu_actual", "cpu_predicted", "cpu_lower", "cpu_upper",
                    "anomaly_score", "replicas_after", "model_r2"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df.sort_values("timestamp").tail(n).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()


def _get_replicas() -> int:
    try:
        with open(SCALING_STATE_FILE) as f:
            return int(json.load(f).get("replicas", 2))
    except Exception:
        return 2


def _cost_savings(pred: pd.DataFrame) -> dict:
    baseline_r = 8
    cost_per = 0.05
    if pred.empty or "replicas_after" not in pred.columns:
        return {}
    avg_r = pred["replicas_after"].mean()
    hours = len(pred) * 10 / 3600
    ai_cost = avg_r * cost_per * max(hours, 1/360)
    base_cost = baseline_r * cost_per * max(hours, 1/360)
    savings = (1 - ai_cost / base_cost) * 100 if base_cost else 0
    return {"avg_replicas": round(avg_r, 2), "savings_pct": round(savings, 1),
            "monthly_ai": round(ai_cost / max(hours, 1/360) * 720, 2),
            "monthly_base": round(base_cost / max(hours, 1/360) * 720, 2)}


# ─── sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("⚡ AIOps")
    st.caption("Intelligent Cloud Resource Management")
    st.divider()
    window = st.slider("Data window (rows)", 50, 500, 200, 50)
    auto_refresh = st.toggle("Auto-refresh", value=True)
    refresh_rate = st.slider("Refresh interval (s)", 2, 30, REFRESH_INTERVAL)
    st.divider()
    replicas = _get_replicas()
    st.metric("Current Replicas", replicas)
    st.caption(f"Scaling state: `{SCALING_STATE_FILE}`")


# ─── render (Streamlit re-runs this script on each rerun call) ────────────────

metrics = _load_metrics(window)
pred = _load_pred_log(window)
cost = _cost_savings(pred)
replicas = _get_replicas()

st.title("AIOps — Intelligent Cloud Resource Management")

# ── KPI row ───────────────────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)
if not metrics.empty:
    last_cpu = metrics["cpu"].iloc[-1]
    last_mem = metrics["memory"].iloc[-1]
    k1.metric("CPU Usage", f"{last_cpu:.1f}%",
              delta=f"{last_cpu - metrics['cpu'].iloc[-2]:.1f}%" if len(metrics) > 1 else None)
    k2.metric("Memory", f"{last_mem:.1f}%")
else:
    k1.metric("CPU Usage", "—")
    k2.metric("Memory", "—")

k3.metric("Replicas", replicas)

if not pred.empty and "cpu_predicted" in pred.columns:
    last_pred = pred["cpu_predicted"].iloc[-1]
    k4.metric("Predicted CPU", f"{last_pred:.1f}%")
    r2 = pred["model_r2"].iloc[-1] if "model_r2" in pred.columns else None
    k5.metric("Model R²", f"{r2:.3f}" if r2 is not None else "—")
else:
    k4.metric("Predicted CPU", "—")
    k5.metric("Model R²", "—")

st.divider()

# ── CPU actual vs predicted ───────────────────────────────────────────
col_left, col_right = st.columns([3, 2])

with col_left:
    st.subheader("CPU: Actual vs Predicted")
    if not pred.empty and "cpu_actual" in pred.columns:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=pred["timestamp"], y=pred["cpu_actual"],
            name="Actual CPU", line=dict(color="#4FC3F7", width=2)
        ))
        fig.add_trace(go.Scatter(
            x=pred["timestamp"], y=pred["cpu_predicted"],
            name="Predicted CPU", line=dict(color="#FF8A65", width=2, dash="dash")
        ))
        if "cpu_upper" in pred.columns and "cpu_lower" in pred.columns:
            fig.add_trace(go.Scatter(
                x=pd.concat([pred["timestamp"], pred["timestamp"][::-1]]),
                y=pd.concat([pred["cpu_upper"], pred["cpu_lower"][::-1]]),
                fill="toself", fillcolor="rgba(255,138,101,0.15)",
                line=dict(color="rgba(0,0,0,0)"),
                name="95% CI", showlegend=True
            ))
        fig.add_hline(y=75, line_dash="dot", line_color="red",
                      annotation_text="Scale-up (75%)")
        fig.add_hline(y=40, line_dash="dot", line_color="green",
                      annotation_text="Scale-down (40%)")
        fig.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0),
                          legend=dict(orientation="h"),
                          paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Waiting for prediction data…")

with col_right:
    st.subheader("Replica Count Over Time")
    if not pred.empty and "replicas_after" in pred.columns:
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=pred["timestamp"], y=pred["replicas_after"],
            name="Replicas", fill="tozeroy",
            line=dict(color="#A5D6A7", width=2),
            fillcolor="rgba(165,214,167,0.3)"
        ))
        fig2.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0),
                           yaxis=dict(range=[0, 9]),
                           paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("Waiting for scaling data…")

st.divider()

# ── Anomaly score + Memory ────────────────────────────────────────────
col3, col4 = st.columns(2)

with col3:
    st.subheader("Anomaly Score")
    if not pred.empty and "anomaly_score" in pred.columns:
        anomaly_mask = pred["anomaly"].astype(str).str.lower().isin(["true", "1"])
        fig3 = go.Figure()
        fig3.add_trace(go.Scatter(
            x=pred["timestamp"], y=pred["anomaly_score"],
            mode="lines", name="Anomaly Score",
            line=dict(color="#CE93D8", width=1.5)
        ))
        # Highlight anomaly points
        anomaly_pts = pred[anomaly_mask]
        if not anomaly_pts.empty:
            fig3.add_trace(go.Scatter(
                x=anomaly_pts["timestamp"], y=anomaly_pts["anomaly_score"],
                mode="markers", name="Anomaly",
                marker=dict(color="red", size=8, symbol="x")
            ))
        fig3.update_layout(height=250, margin=dict(l=0, r=0, t=10, b=0),
                           paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("Waiting for anomaly data…")

with col4:
    st.subheader("Memory Usage")
    if not metrics.empty and "memory" in metrics.columns:
        fig4 = go.Figure()
        fig4.add_trace(go.Scatter(
            x=metrics["timestamp"], y=metrics["memory"],
            fill="tozeroy", name="Memory %",
            line=dict(color="#80DEEA"),
            fillcolor="rgba(128,222,234,0.25)"
        ))
        fig4.update_layout(height=250, margin=dict(l=0, r=0, t=10, b=0),
                           yaxis=dict(range=[0, 100]),
                           paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig4, use_container_width=True)
    else:
        st.info("Waiting for metrics…")

st.divider()

# ── RL learning curve + Cost ──────────────────────────────────────────
col5, col6 = st.columns(2)

with col5:
    st.subheader("RL Learning Curve")
    if not pred.empty and "rl_action" in pred.columns:
        action_map = {"scale_up": 1, "hold": 0, "scale_down": -1, "rule_based": 0}
        pred["action_numeric"] = pred["rl_action"].map(action_map).fillna(0)
        fig5 = go.Figure()
        fig5.add_trace(go.Scatter(
            x=pred.index, y=pred["action_numeric"].rolling(10, min_periods=1).mean(),
            name="Action (smoothed)", line=dict(color="#FFD54F", width=2)
        ))
        if "model_r2" in pred.columns:
            fig5.add_trace(go.Scatter(
                x=pred.index, y=pred["model_r2"],
                name="R² (model quality)", line=dict(color="#81C784", width=1.5, dash="dot"),
                yaxis="y2"
            ))
        fig5.update_layout(
            height=250, margin=dict(l=0, r=0, t=10, b=0),
            yaxis=dict(title="Action"),
            yaxis2=dict(title="R²", overlaying="y", side="right", range=[0, 1]),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(fig5, use_container_width=True)
    else:
        st.info("Waiting for RL data…")

with col6:
    st.subheader("Cost Savings")
    if cost:
        c1, c2 = st.columns(2)
        c1.metric("Monthly (AI)", f"${cost['monthly_ai']}")
        c2.metric("Monthly (Baseline)", f"${cost['monthly_base']}")
        st.metric("Cost Savings", f"{cost['savings_pct']}%",
                  delta=f"{cost['savings_pct']}% vs always-max")
        st.caption(f"Avg replicas: {cost['avg_replicas']} vs baseline 8")

        # Gauge chart
        fig6 = go.Figure(go.Indicator(
            mode="gauge+number",
            value=cost["savings_pct"],
            number={"suffix": "%"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": "#66BB6A"},
                "steps": [
                    {"range": [0, 50], "color": "#EF9A9A"},
                    {"range": [50, 75], "color": "#FFF176"},
                    {"range": [75, 100], "color": "#A5D6A7"},
                ],
            },
            title={"text": "Savings vs Always-Max"},
        ))
        fig6.update_layout(height=200, margin=dict(l=20, r=20, t=40, b=10),
                           paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig6, use_container_width=True)
    else:
        st.info("Waiting for enough data for cost analysis…")

# ── Drift events table ────────────────────────────────────────────────
if not pred.empty and "drift_detected" in pred.columns:
    drift_rows = pred[pred["drift_detected"].astype(str).str.lower().isin(["true", "1"])]
    if not drift_rows.empty:
        st.divider()
        st.subheader(f"Concept Drift Events ({len(drift_rows)} detected)")
        st.dataframe(
            drift_rows[["timestamp", "cpu_actual", "cpu_predicted", "replicas_after"]].tail(10),
            use_container_width=True,
        )

if auto_refresh:
    time.sleep(refresh_rate)
    st.rerun()
