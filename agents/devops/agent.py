"""DevOps Assistant agent — runs on EC2 worker node, calls local Ollama."""

import os
import time
from datetime import datetime

import psutil
import requests
from flask import Flask, jsonify, request
from flask.wrappers import Response

app = Flask(__name__)

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODEL      = os.environ.get("MODEL", "gemma3:1b")
AGENT_ID   = "devops"
WORKER_ID  = os.environ.get("WORKER_ID", "2")

SYSTEM_PROMPT = """You are an expert DevOps and Cloud Infrastructure Assistant AI. You have deep knowledge of:
- AWS (EC2, Auto Scaling, Load Balancers, IAM, VPC, S3, RDS)
- Docker and Docker Compose
- Kubernetes and Helm
- Ansible, Terraform, and infrastructure-as-code
- Nginx, load balancing, and reverse proxies
- CI/CD pipelines (GitHub Actions, Jenkins, GitLab CI)
- Linux system administration
- Monitoring, observability, and AIOps
- Networking, firewalls, and security groups
- Ollama and local LLM deployment

When answering:
- Be specific with commands, configs, and file contents when relevant
- Explain the WHY behind recommendations
- Point out security or reliability risks
- Format commands in code blocks
- Keep explanations practical and production-focused

You are running inside an AIOps auto-scaling system on AWS EC2."""


@app.after_request
def _cors(res: Response) -> Response:
    res.headers["Access-Control-Allow-Origin"] = "*"
    res.headers["Access-Control-Allow-Headers"] = "Content-Type, ngrok-skip-browser-warning"
    res.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return res

@app.before_request
def _preflight():
    if request.method == "OPTIONS":
        return _cors(app.make_default_options_response())


@app.route("/health")
def health():
    return jsonify({
        "agent": AGENT_ID,
        "worker": WORKER_ID,
        "model": MODEL,
        "ollama": _check_ollama(),
        "cpu": psutil.cpu_percent(interval=None),
        "memory": psutil.virtual_memory().percent,
    })


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    message = data.get("message", "").strip()
    if not message:
        return jsonify({"error": "message is required"}), 400

    t0 = time.perf_counter()
    response, error = _call_ollama(message)
    elapsed = round(time.perf_counter() - t0, 2)

    if error:
        return jsonify({"error": error}), 502

    return jsonify({
        "response": response,
        "agent": AGENT_ID,
        "worker": f"ec2-worker-{WORKER_ID}",
        "model": MODEL,
        "elapsed": elapsed,
        "timestamp": datetime.utcnow().isoformat(),
    })


def _call_ollama(message: str) -> tuple[str, str | None]:
    try:
        res = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": MODEL,
                "stream": False,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": message},
                ],
                "options": {"temperature": 0.6, "num_predict": 512},
            },
            timeout=120,
        )
        res.raise_for_status()
        return res.json()["message"]["content"], None
    except requests.Timeout:
        return "", "Ollama request timed out — model may still be loading"
    except Exception as e:
        return "", str(e)


def _check_ollama() -> str:
    try:
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        return "ok"
    except Exception:
        return "unreachable"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=6000, debug=False)
