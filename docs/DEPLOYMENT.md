# Deployment Guide

## Arsitektur Production
- Public traffic: `https://app.your-domain.com` -> Host Nginx (80/443)
- Host Nginx proxy ke Docker Nginx internal: `http://127.0.0.1:${APP_HTTP_PORT:-8080}`
- Docker Nginx proxy ke `backend:8000` dan `frontend:8080`
- Database PostgreSQL hanya internal network Docker

## Fresh Local Docker Validation
```bash
cp .env.staging.example .env
docker compose -p hpb_ai_video down --remove-orphans
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml ps
curl http://localhost:8080/api/health/live
curl http://localhost:8080/api/health/ready
SMOKE_BASE_URL=http://localhost:8080 ./.venv/bin/python scripts/smoke_ai_video.py
```

## Avoiding Old Container Conflicts
```bash
docker ps
lsof -i :80
lsof -i :8080
lsof -i :5175
lsof -i :8000
docker compose -p hpb_ai_video down --remove-orphans
```

## Default Ports
- Docker stack HTTP: `APP_HTTP_PORT=8080` (localhost bind di mode production compose)
- Backend internal: `8000`
- Frontend internal: `8080`
- PostgreSQL internal only (no public port)

## Setup Environment Production
1. Copy template:
```bash
cp .env.production.example .env
```
2. Isi nilai wajib:
- `APP_ENV=production`
- `APP_HTTP_PORT=8080`
- `PUBLIC_BASE_URL=https://app.your-domain.com`
- `ALLOWED_ORIGINS=https://app.your-domain.com`
- `ENABLE_API_DOCS=false`
- `DATABASE_URL=postgresql+asyncpg://...`
- `ADMIN_API_KEY=<strong-key>`
- `FORWARDED_ALLOW_IPS=127.0.0.1,172.16.0.0/12`

3. Validasi env:
```bash
python3 scripts/validate_production_env.py
```

## Start Staging/Production
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml ps
```

## Init & Check DB
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml exec backend python scripts/init_db.py
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml exec backend python scripts/check_db.py
```

## Health Checks
```bash
curl http://localhost:8080/api/health/live
curl http://localhost:8080/api/health/ready
curl http://localhost:8080/api/health
```

## Smoke Test
```bash
SMOKE_BASE_URL=http://localhost:8080 ./.venv/bin/python scripts/smoke_ai_video.py
```

## One-command Go-Live Evidence Collection
Fallback-only (tanpa real provider):
```bash
APP_DOMAIN=app.your-domain.com \
PUBLIC_BASE_URL=https://app.your-domain.com \
DEPLOY_PROJECT_NAME=hpb_ai_video \
RUN_REAL_PROVIDER_SMOKE=false \
./scripts/collect_go_live_evidence.sh
```

Real provider (jalankan sekali):
```bash
APP_DOMAIN=app.your-domain.com \
PUBLIC_BASE_URL=https://app.your-domain.com \
DEPLOY_PROJECT_NAME=hpb_ai_video \
RUN_REAL_PROVIDER_SMOKE=true \
./scripts/collect_go_live_evidence.sh
```

Verifier:
```bash
python3 scripts/verify_go_live_report.py
```

## Deploy Script
```bash
DEPLOY_PROJECT_NAME=hpb_ai_video DEPLOY_BASE_URL=https://app.your-domain.com ./scripts/deploy_production.sh
```

## Rollback
```bash
DEPLOY_PROJECT_NAME=hpb_ai_video ./scripts/rollback_production.sh <previous_commit> https://app.your-domain.com
```

## Restart Services
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml restart
```

## Logs
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs -f backend
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs -f nginx
```

## Troubleshooting
- Port already in use: ubah `APP_HTTP_PORT` atau stop proses lama.
- Health endpoint returns old app: `down --remove-orphans`, cek `docker ps`.
- Build context too large: pastikan `.dockerignore` aktif.
- Database not ready: cek `docker compose logs db`.
- Frontend cannot reach `/api`: cek route proxy Nginx.
- Smoke dependency issue: smoke pakai `urllib` bawaan Python.
