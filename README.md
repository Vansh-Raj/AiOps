# AIOps — Intelligent Cloud Resource Management System

An integrated AI-driven system combining **predictive analytics**, **anomaly detection**, **reinforcement learning**, and **adaptive autoscaling** into a single operational platform. Deployable locally, via Docker Compose, or to remote servers using Ansible.

---

## Table of Contents

- [Architecture](#architecture)
- [AI Components](#ai-components)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
  - [Local (Python)](#1-local-python)
  - [Docker Compose](#2-docker-compose)
  - [Ansible (Remote Server)](#3-ansible-remote-server)
- [Running Components Individually](#running-components-individually)
- [API Reference](#api-reference)
- [Ansible Playbooks](#ansible-playbooks)
- [Statistical Validation](#statistical-validation)
- [Cost Model](#cost-model)
- [Configuration](#configuration)
- [Limitations](#limitations)
- [Technology Stack](#technology-stack)

---

## Architecture

```
                        ┌──────────────────────────────────────┐
                        │          AI Engine (predictor.py)    │
                        │  ┌─────────────┐  ┌───────────────┐ │
User ──▶ Flask App ────▶│  │ Random      │  │ Isolation     │ │
         (app.py)       │  │ Forest      │  │ Forest        │ │
            │           │  │ (CPU pred.) │  │ (Anomaly det.)│ │
            │ metrics   │  └─────────────┘  └───────────────┘ │
            ▼           │  ┌─────────────┐  ┌───────────────┐ │
       metrics.csv ────▶│  │ Q-Learning  │  │ ADWIN Drift   │ │
            ▲           │  │ RL Agent    │  │ Detector      │ │
            │           │  └─────────────┘  └───────────────┘ │
  Traffic   │           └──────────────┬───────────────────────┘
  Generator │                          │ scaling decision
  (traffic_ │                          ▼
  generator │                 scaling_state.json
  .py)      │                          │
            │                          ▼
            │              Orchestration (docker_simulator.py)
            │              Simulates HPA — adjusts replica count
            │
            └──────────────────────────────────────────────────▶
                                  Dashboard (dashboard.py)
                            Real-time Streamlit visualisation
                          CPU · Predictions · Anomalies · Cost
```

**Data flow:**
1. Traffic Generator sends HTTP requests to the Flask app.
2. Flask logs CPU, memory, response time, and request count to `metrics.csv`.
3. The AI Engine reads `metrics.csv`, trains a model, predicts next-tick CPU, detects anomalies, and decides a replica count.
4. The scaling decision is written to `scaling_state.json`.
5. The HPA simulator reads `scaling_state.json` and reconciles the container count.
6. The Streamlit dashboard reads all data files and renders live charts.

---

## AI Components

### A — CPU Predictor (Random Forest Regressor)

| Detail | Value |
|---|---|
| Algorithm | `sklearn.ensemble.RandomForestRegressor` |
| Features | CPU, memory, response time, request count + rolling averages (3, 5) + lag features (1, 2) |
| Validation | 5-fold cross-validation → MAE, RMSE, R² |
| Output | Predicted CPU + 95% confidence interval (tree-variance method) |

### B — Anomaly Detector (Isolation Forest)

| Detail | Value |
|---|---|
| Algorithm | `sklearn.ensemble.IsolationForest` |
| Contamination | 10% |
| Output | Binary anomaly flag + continuous anomaly score |

### C — Autoscaler (Q-Learning RL Agent)

| Detail | Value |
|---|---|
| State space | (CPU bucket × replica count) → 64 states |
| Actions | `scale_down` / `hold` / `scale_up` |
| Reward | +2 in sweet spot (40–75%), −5 on SLA breach risk (>85%), −2 over-provisioned |
| Exploration | ε-greedy with decay: 0.30 → 0.05 |
| Hyperparameters | α=0.10, γ=0.95 |

### D — Concept Drift Detector (ADWIN-inspired)

| Detail | Value |
|---|---|
| Method | Sliding-window z-score test |
| Window | 50 samples |
| Threshold | z > 2.5 triggers drift |
| Response | Resets reference distribution to current window |

### Scaling Logic

```
IF predicted_cpu > 75%  →  scale UP   (add 1 replica)
IF predicted_cpu < 40%  →  scale DOWN (remove 1 replica)
Replicas clamped to [1, 8]

RL agent augments rule-based decisions with learned policies.
```

---

## Project Structure

```
aiops/
├── app.py                  # Flask web service — metrics source
├── traffic_generator.py    # Workload simulator (5 traffic patterns)
├── predictor.py            # AI engine (RF + IsoForest + Q-Learning + ADWIN)
├── dashboard.py            # Streamlit real-time dashboard
├── docker_simulator.py     # HPA / container lifecycle simulator
├── validation.py           # Statistical validation + cost report
├── start.py                # Master launcher (all components)
│
├── Dockerfile              # Container image for all Python services
├── docker-compose.yml      # Full stack: app / predictor / traffic / hpa / dashboard
├── .dockerignore
├── requirements.txt
│
└── ansible/
    ├── ansible.cfg
    ├── inventory/
    │   └── hosts.ini           # Server inventory — edit with your IPs
    ├── playbooks/
    │   ├── setup.yml           # Provision server — install Docker, harden OS
    │   ├── deploy.yml          # Rolling deploy + health check
    │   ├── scale.yml           # Live replica scaling via API
    │   └── rollback.yml        # Stop, clear state, restart clean
    └── roles/
        ├── docker/             # Docker Engine installation role
        │   ├── tasks/main.yml
        │   └── handlers/main.yml
        └── aiops/              # AIOps application role
            ├── defaults/main.yml
            ├── vars/main.yml
            ├── tasks/main.yml
            ├── handlers/main.yml
            └── templates/
                └── docker-compose.override.yml.j2

# Auto-created at runtime
├── metrics.csv             # Live metrics from Flask
├── predictor_log.csv       # Prediction history + RL actions
├── scaling_state.json      # Current desired replica count
├── validation_report.json  # Full statistical report
├── containers.json         # Simulated container registry
└── docker_events.json      # Container lifecycle event log
```

---

## Prerequisites

### Local / Python

| Requirement | Version |
|---|---|
| Python | ≥ 3.11 |
| pip | latest |

### Docker

| Requirement | Version |
|---|---|
| Docker Engine | ≥ 24 |
| Docker Compose plugin | ≥ 2.20 |

### Ansible

| Requirement | Version |
|---|---|
| Ansible | ≥ 2.15 |
| `community.docker` collection | latest |
| `community.general` collection | latest |
| `ansible.posix` collection | latest |
| Target OS | Ubuntu 22.04 LTS |

---

## Quick Start

### 1. Local (Python)

```bash
# Clone the repository
git clone <repo-url>
cd aiops

# Install dependencies
pip install -r requirements.txt

# Start all components with one command
python start.py
```

**Optional flags:**

```bash
python start.py --traffic burst      # traffic pattern: normal|burst|ramp|stress|full
python start.py --interval 5         # predictor tick every 5 seconds
python start.py --no-rl              # rule-based scaling only (no Q-Learning)
```

**Access:**
- Dashboard → [http://localhost:8501](http://localhost:8501)
- API → [http://localhost:5000](http://localhost:5000)

---

### 2. Docker Compose

```bash
# Build images and start all services
docker compose up --build

# Start in background
docker compose up --build -d

# Follow logs for a specific service
docker compose logs -f predictor
docker compose logs -f app

# Stop everything
docker compose down

# Stop and remove data volume (full reset)
docker compose down -v
```

**Services started:**

| Service | Port | Description |
|---|---|---|
| `app` | 5000 | Flask API |
| `dashboard` | 8501 | Streamlit dashboard |
| `predictor` | — | AI engine (internal) |
| `traffic` | — | Traffic generator (internal) |
| `hpa` | — | HPA reconciliation loop (internal) |

> `predictor`, `traffic`, and `hpa` share a named volume (`aiops-data`) with `app` for data file exchange.

---

### 3. Ansible (Remote Server)

#### Step 1 — Edit inventory

Open [ansible/inventory/hosts.ini](ansible/inventory/hosts.ini) and replace the placeholder IPs:

```ini
[app_servers]
aiops-node-01 ansible_host=YOUR_SERVER_IP
```

For local testing without SSH:

```ini
[local]
localhost ansible_connection=local
```

#### Step 2 — Install required Ansible collections

```bash
ansible-galaxy collection install community.docker community.general ansible.posix
```

#### Step 3 — Provision the server

Installs Docker Engine, hardens the OS with UFW and fail2ban:

```bash
cd ansible
ansible-playbook playbooks/setup.yml
```

#### Step 4 — Deploy the application

Syncs code, builds images, starts the stack, and verifies health:

```bash
ansible-playbook playbooks/deploy.yml
```

Run only specific phases using tags:

```bash
ansible-playbook playbooks/deploy.yml --tags build      # rebuild images only
ansible-playbook playbooks/deploy.yml --tags restart    # restart without rebuild
ansible-playbook playbooks/deploy.yml --tags validate   # run statistical validation
```

---

## Running Components Individually

Useful for development or demos where you want control over each process.

```bash
# Terminal 1 — Flask web app
python app.py

# Terminal 2 — Traffic generator
python traffic_generator.py --mode normal      # steady 2 RPS
python traffic_generator.py --mode burst       # alternating spike/idle phases
python traffic_generator.py --mode ramp        # 1 → 20 RPS ramp
python traffic_generator.py --mode stress      # sustained high load
python traffic_generator.py --mode continuous --rps 8
python traffic_generator.py --mode full        # cycles all patterns (best for demo)

# Terminal 3 — AI predictor
python predictor.py --interval 10              # predict every 10 seconds
python predictor.py --interval 5 --no-rl      # rule-based only

# Terminal 4 — Streamlit dashboard
streamlit run dashboard.py

# Terminal 5 — HPA reconciliation loop
python docker_simulator.py hpa --interval 5

# Terminal 6 — Docker simulator commands
python docker_simulator.py up                  # scale containers to desired count
python docker_simulator.py ps                  # list running containers
python docker_simulator.py logs --tail 30      # show last 30 events
python docker_simulator.py cost                # print cost comparison report

# Terminal 7 — Statistical validation (run after ~2 minutes of data)
python validation.py
```

---

## API Reference

All endpoints served by `app.py` on port `5000`.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Service status and current workload |
| `GET` | `/process` | Process a request, log metrics, return response time |
| `GET` | `/metrics` | Last 100 metric rows (JSON array) |
| `GET` | `/health` | Health check — CPU, memory, replicas, workload |
| `GET` | `/replicas` | Current replica count |
| `POST` | `/replicas/set` | Manually set replica count |
| `POST` | `/workload/set` | Change traffic workload profile |
| `POST` | `/reset` | Reset all metrics and state |

### Examples

```bash
# Health check
curl http://localhost:5000/health

# Set replicas to 4
curl -X POST http://localhost:5000/replicas/set \
     -H "Content-Type: application/json" \
     -d '{"replicas": 4}'

# Switch to spike workload
curl -X POST http://localhost:5000/workload/set \
     -H "Content-Type: application/json" \
     -d '{"mode": "spike"}'

# Available workload modes: normal | spike | ramp | idle | stress
```

---

## Ansible Playbooks

### `setup.yml` — Server Provisioning

Prepares a fresh Ubuntu 22.04 server.

```bash
ansible-playbook playbooks/setup.yml
ansible-playbook playbooks/setup.yml -l aiops-node-01   # single node
```

**What it does:**
- Upgrades all system packages
- Installs Docker Engine + Compose plugin
- Installs curl, git, rsync, htop, fail2ban
- Enables UFW (deny all inbound except SSH)
- Starts fail2ban

---

### `deploy.yml` — Application Deployment

Rolling deploy: one node at a time, with health verification after each.

```bash
ansible-playbook playbooks/deploy.yml
ansible-playbook playbooks/deploy.yml -l aiops-node-01   # single node
ansible-playbook playbooks/deploy.yml --tags validate    # + run validation
```

**What it does:**
- Syncs project files via rsync (excludes `.git`, `__pycache__`, data files)
- Renders `docker-compose.override.yml` from Ansible variables
- Builds Docker images
- Starts all services and waits for health check
- Opens firewall ports 5000 and 8501
- Writes deployment timestamp to `deploy.log`

---

### `scale.yml` — Live Scaling

Calls the running API to change replica count without redeployment.

```bash
# Scale to 4 replicas
ansible-playbook playbooks/scale.yml -e "replicas=4"

# Scale down and switch to idle workload
ansible-playbook playbooks/scale.yml -e "replicas=1 workload=idle"

# Stress test at max replicas
ansible-playbook playbooks/scale.yml -e "replicas=8 workload=stress"
```

---

### `rollback.yml` — Emergency Rollback

Stops the stack, clears all data files, and restarts with defaults.

```bash
ansible-playbook playbooks/rollback.yml
```

> **Warning:** This deletes `metrics.csv`, `predictor_log.csv`, and all JSON state files on the target host. Use only when a clean restart is needed.

---

## Statistical Validation

Run after at least 2 minutes of predictor data has accumulated:

```bash
python validation.py
# Output: validation_report.json + console summary
```

**Metrics computed:**

| Metric | Target |
|---|---|
| MAE | < 5% |
| RMSE | < 8% |
| R² | > 0.85 |
| 95% CI | Computed from error distribution |
| Paired t-test | p-value reported |
| KS test | Distribution comparison |
| Spearman ρ | Rank correlation |
| SLA breach rate | CPU > 85% ticks (%) |
| Anomaly rate | % of ticks flagged |
| Drift events | Total ADWIN triggers |

Run inside Docker:

```bash
docker compose exec predictor python validation.py
```

Run via Ansible:

```bash
ansible-playbook playbooks/deploy.yml --tags validate
```

---

## Cost Model

The system continuously tracks replica counts and computes cost vs an always-maximum baseline.

| Metric | Baseline (always 8) | AI-Scaled |
|---|---|---|
| Avg replicas | 8 | ~1.8 |
| Cost/hour | $0.40 | ~$0.09 |
| Monthly (720 hr) | $288 | ~$65 |
| SLA breaches | 0 | < 5 |
| **Savings** | — | **~77%** |

> Costs use `$0.05 / replica / hour`. Adjust `COST_PER_REPLICA_PER_HOUR` in `docker_simulator.py` and `validation.py` to match your actual pricing.

View live cost report:

```bash
python docker_simulator.py cost
```

---

## Configuration

### Environment Variables

All services respect these environment variables, set in `docker-compose.yml` or the Ansible override template:

| Variable | Default | Description |
|---|---|---|
| `METRICS_FILE` | `metrics.csv` | Path to metrics log |
| `SCALING_STATE_FILE` | `scaling_state.json` | Desired replica count file |
| `PREDICTOR_LOG` | `predictor_log.csv` | Prediction + RL action history |
| `APP_URL` | `http://localhost:5000` | Flask app URL (used by predictor) |

### Scaling Thresholds (`predictor.py`)

```python
SCALE_UP_THRESHOLD   = 75.0    # % CPU → add replica
SCALE_DOWN_THRESHOLD = 40.0    # % CPU → remove replica
MIN_REPLICAS         = 1
MAX_REPLICAS         = 8
```

### Q-Learning Hyperparameters (`predictor.py`)

```python
ALPHA          = 0.10    # learning rate
GAMMA          = 0.95    # discount factor
EPSILON_START  = 0.30    # initial exploration rate
EPSILON_MIN    = 0.05    # minimum exploration rate
EPSILON_DECAY  = 0.995   # per-step decay multiplier
```

### Ansible Defaults (`ansible/roles/aiops/defaults/main.yml`)

```yaml
aiops_user:          aiops
aiops_dir:           /opt/aiops
aiops_data_dir:      /opt/aiops/data
flask_port:          5000
dashboard_port:      8501
predictor_interval:  10      # seconds between AI ticks
scale_min_replicas:  1
scale_max_replicas:  8
```

---

## Limitations

| Limitation | Solution Applied |
|---|---|
| No real Kubernetes | `docker_simulator.py` — full HPA reconciliation loop |
| Docker not always available | Pure-Python simulator as fallback |
| Static pricing | Configurable cost model with SLA breach penalties |
| No concept drift handling | ADWIN-inspired sliding-window drift detector |
| RL cold start | ε-greedy exploration with decay; rule-based fallback |
| No large-scale testing | Multi-threaded concurrent request simulation |
| Single-node deployment | Ansible serial rolling deploy supports multi-node |

---

## Technology Stack

| Layer | Technology |
|---|---|
| Web Service | Flask 3 (Python) |
| System Monitoring | psutil |
| Data Processing | Pandas, NumPy |
| ML — Prediction | scikit-learn RandomForestRegressor |
| ML — Anomaly | scikit-learn IsolationForest |
| ML — Autoscaling | Custom Q-Learning agent |
| Drift Detection | Custom ADWIN-inspired detector |
| Statistical Tests | SciPy (t-test, KS-test, Spearman) |
| Dashboard | Streamlit + Plotly |
| Containerisation | Docker + Docker Compose |
| Infrastructure Automation | Ansible (community.docker, community.general) |
| Orchestration Simulator | docker_simulator.py (no Docker required) |
