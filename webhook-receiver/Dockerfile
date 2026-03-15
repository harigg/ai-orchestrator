FROM python:3.12-slim

# git is needed for clone/commit/push operations
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY webhook-receiver/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy source — no .env files, no secrets
COPY shared/ /app/shared/
COPY agents/ /app/agents/
COPY webhook-receiver/ /app/

# Ensure shared lib and agents are on the path
ENV PYTHONPATH=/app:/app/shared

EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
