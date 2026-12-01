# API-only image for Render / any container host.
# The frontend is served by Netlify, so the Node build stage is not needed here.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MUNGPT_DB_PATH=/app/data/mungpt.db \
    HF_HOME=/app/data/hf-cache \
    MUNGPT_ENV=production

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/data

EXPOSE 8010

# Render injects $PORT; fall back to 8010 for local docker runs.
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8010} --proxy-headers"]
