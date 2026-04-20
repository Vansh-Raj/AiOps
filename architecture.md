┌─────────────────────────────────────────────────────────────────────────┐
│                         DEVELOPER MACHINE (Local)                       │
│                                                                         │
│  ┌─────────────────┐    ansible-playbook     ┌──────────────────────┐  │
│  │   Ansible CLI   │ ──────────────────────► │   AWS EC2 Instances  │  │
│  │  (provision /   │                         └──────────────────────┘  │
│  │   terminate)    │    vercel --prod                                   │
│  └─────────────────┘ ──────────────────────► Vercel CDN (React UI)     │
└─────────────────────────────────────────────────────────────────────────┘
                │
                │ SSH / AWS API
                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│              T3 Micro #1 — CONTROL PLANE  (44.220.147.16)               │
│                                                                         │
│  ┌──────────────┐   ┌─────────────────┐   ┌────────────────────────┐  │
│  │    Nginx     │   │   Flask API     │   │   AIOps Predictor      │  │
│  │ (port 80)    │   │   (port 5000)   │   │   (predictor.py)       │  │
│  │              │   │                 │   │                        │  │
│  │ Load Balance │   │ • /health       │   │ • Random Forest (CPU   │  │
│  │ /agent/      │   │ • /metrics      │   │   prediction + 95% CI) │  │
│  │ analyst/ ────┼──►│ • /chat ────────┼──►│ • Isolation Forest     │  │
│  │ devops/  ────┼──►│ • /workers      │   │   (anomaly detection)  │  │
│  │ code/    ────┼──►│ • /workload/set │   │ • Q-Learning RL agent  │  │
│  │              │   │ • /replicas/set │   │ • ADWIN drift detect   │  │
│  └──────────────┘   │ • /reset        │   │                        │  │
│         ▲           └─────────────────┘   │  Every 10s:            │  │
│         │                  │               │  1. Read metrics.csv   │  │
│         │            workers.json          │  2. Train RF model     │  │
│         │                  │               │  3. Predict next CPU   │  │
│         │           ┌──────▼──────┐        │  4. RL/rule decision   │  │
│         │           │ Traffic Gen │        │  5. Call Ansible if    │  │
│         │           │ (20 RPS)    │        │     scale needed       │  │
│         │           └─────────────┘        └────────────────────────┘  │
│         │                                            │                  │
│         │                                    ansible-playbook           │
│         │                                  provision/terminate          │
└─────────┼────────────────────────────────────────────┼─────────────────┘
          │                                            │
          │ HTTP (agent proxy)              AWS EC2 API (boto3)
          │                                            │
          ▼                                            ▼
┌─────────────────────────────┐      ┌────────────────────────────────┐
│  T3 Micro #2 — BASE WORKER  │      │  T3 Micro #3/#4 — ON-DEMAND    │
│       (50.19.194.194)       │      │  (provisioned by Ansible)      │
│                             │      │                                │
│  ┌─────────────────────┐   │      │  ┌────────────────────────┐   │
│  │  Ollama (port 11434)│   │      │  │  Ollama (port 11434)   │   │
│  │  Model: tinyllama   │   │      │  │  Model: tinyllama      │   │
│  └─────────────────────┘   │      │  └────────────────────────┘   │
│                             │      │                                │
│  ┌──────┐┌──────┐┌──────┐  │      │  ┌──────────────────────┐    │
│  │:6001 ││:6002 ││:6003 │  │      │  │ :6002 devops agent   │    │
│  │analyst││devops││ code │  │      │  │    OR                │    │
│  │agent ││agent ││agent │  │      │  │ :6003 code agent     │    │
│  └──────┘└──────┘└──────┘  │      │  └──────────────────────┘    │
│                             │      │                                │
│  Always running (24/7)      │      │  Spun up when CPU > 55%       │
│  ~$8/month                  │      │  Terminated when CPU < 25%    │
└─────────────────────────────┘      │  ~$8/month each (on-demand)   │
                                     └────────────────────────────────┘
                                                    ▲
                                                    │
                              ┌─────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                    VERCEL — React Dashboard (HTTPS)                     │
│                    dashboard-topaz-rho.vercel.app                       │
│                                                                         │
│  ┌────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │  Landing   │  │  Data Analyst│  │   DevOps     │  │   Admin     │  │
│  │   Page     │  │  Chat UI     │  │  Assistant   │  │  Analytics  │  │
│  │            │  │              │  │  Chat UI     │  │             │  │
│  │ 4 options  │  │ POST /chat   │  │ POST /chat   │  │ CPU charts  │  │
│  │            │  │ agent=analyst│  │ agent=devops │  │ Replica     │  │
│  └────────────┘  └──────────────┘  └──────────────┘  │ Anomaly     │  │
│                                                        │ RL actions  │  │
│                  ┌──────────────┐                      │ Cost panel  │  │
│                  │ Code Reviewer│                      │ Manual ctrl │  │
│                  │  Chat UI     │                      └─────────────┘  │
│                  │ POST /chat   │                                        │
│                  │ agent=code   │      Polls every 5s via ngrok tunnel  │
│                  └──────────────┘      https://xxx.ngrok-free.dev       │
└─────────────────────────────────────────────────────────────────────────┘

DATA FLOW (one prediction cycle):
  1. traffic_generator.py hits /process at 20 RPS
  2. app.py computes simulated CPU (workload profile + real CPU blend)
  3. metrics.csv row appended: timestamp, cpu, memory, response_time, replicas
  4. predictor.py reads last 120 rows every 10s
  5. Trains RandomForest → predicts next CPU with 95% CI
  6. IsolationForest flags anomalies
  7. ADWIN detects distribution drift
  8. Rule-based: if pred_cpu > 55% → scale up, < 25% → scale down
  9. Ansible provisions/terminates EC2 via amazon.aws collection
  10. New worker auto-registers at /workers/register
  11. Nginx reloads with new upstream pool
  12. React dashboard polls /metrics, /predictor-log, /workers every 5s

DOCKER:
  • Dockerfile per agent (analyst/devops/code) — python:3.11-slim + gunicorn
  • docker-compose.yml — all 3 agents + Flask API for local dev
  • Production: agents run as systemd services on EC2 (not Docker)

ANSIBLE PLAYBOOKS:
  • setup-control-plane.yml  — provisions T3 #1, installs Flask + predictor
  • setup-base-worker.yml    — provisions T3 #2, installs Ollama + 3 agents
  • provision-worker.yml     — on-demand: launch EC2, install agent, register
  • terminate-worker.yml     — on-demand: deregister agent, terminate EC2
  • reload-nginx.yml         — regenerates nginx.conf from Jinja2 template
