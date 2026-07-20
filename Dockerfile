FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libgl1 libglib2.0-0 curl \
  && rm -rf /var/lib/apt/lists/*

COPY requirements-core.txt /app/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements-core.txt

# Optional YOLO stage — set ENABLE_YOLO=true to include
ARG ENABLE_YOLO=false
COPY requirements-yolo.txt /app/
RUN if [ "$ENABLE_YOLO" = "true" ]; then \
      pip install --no-cache-dir -r requirements-yolo.txt; \
    fi

COPY backend/ ./backend/
COPY main.py editor.py hooks.py subtitles.py translate.py thumbnail.py s3_uploader.py saasshorts.py app.py worker_runner.py ./
RUN mkdir -p /app/output /app/uploads

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port 8000 --workers ${UVICORN_WORKERS:-1} --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-127.0.0.1,172.16.0.0/12}\""]
