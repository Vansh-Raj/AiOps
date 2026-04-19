FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc python3-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY ../requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agent.py .

ENV OLLAMA_URL=http://localhost:11434 \
    MODEL=gemma3:1b \
    WORKER_ID=2 \
    PYTHONUNBUFFERED=1

EXPOSE 6000

HEALTHCHECK --interval=20s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:6000/health || exit 1

CMD ["gunicorn", "agent:app", "--bind", "0.0.0.0:6000", "--workers", "2", "--timeout", "180"]
