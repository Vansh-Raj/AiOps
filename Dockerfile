FROM python:3.11-slim

WORKDIR /app

# Install system deps for psutil
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Data files live on a named volume so they persist across restarts
VOLUME ["/app/data"]

ENV METRICS_FILE=/app/data/metrics.csv \
    SCALING_STATE_FILE=/app/data/scaling_state.json \
    PREDICTOR_LOG=/app/data/predictor_log.csv \
    PYTHONUNBUFFERED=1

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

CMD ["python", "app.py"]
