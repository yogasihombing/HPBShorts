#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="${DEPLOY_PROJECT_NAME:-hpb_ai_video}"
BASE_URL="${DEPLOY_BASE_URL:-}"
COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.prod.yml)

if [[ -z "${BASE_URL}" ]]; then
  BASE_URL="$(grep -E '^PUBLIC_BASE_URL=' .env 2>/dev/null | tail -n1 | cut -d'=' -f2- || true)"
fi
if [[ -z "${BASE_URL}" ]]; then
  echo "[ERROR] DEPLOY_BASE_URL or PUBLIC_BASE_URL wajib diisi."
  exit 1
fi

echo "[1/5] Validate production env"
python3 scripts/validate_production_env.py

echo "[2/5] Build and start containers"
docker compose -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" up -d --build

echo "[3/5] Wait for readiness"
for i in {1..30}; do
  if curl -fsS "${BASE_URL}/api/health/ready" >/dev/null; then
    echo "[OK] Ready endpoint healthy"
    break
  fi
  if [[ "$i" == "30" ]]; then
    echo "[ERROR] Ready endpoint not healthy in time"
    exit 1
  fi
  sleep 5
done

echo "[4/5] Run smoke test"
if ! SMOKE_BASE_URL="${BASE_URL}" ./.venv/bin/python scripts/smoke_ai_video.py; then
  echo "[ERROR] Smoke test failed."
  echo "Rollback command: DEPLOY_PROJECT_NAME=${PROJECT_NAME} ./scripts/rollback_production.sh <previous_commit> ${BASE_URL}"
  exit 1
fi

echo "[5/5] Deployment success"
docker compose -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" ps
