#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <previous_commit> [base_url]"
  exit 1
fi

PREV_COMMIT="$1"
BASE_URL="${2:-${DEPLOY_BASE_URL:-}}"
PROJECT_NAME="${DEPLOY_PROJECT_NAME:-hpb_ai_video}"
COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.prod.yml)

echo "[WARN] Rolling back code to commit: ${PREV_COMMIT}"

git fetch --all --tags

git checkout "${PREV_COMMIT}"

echo "[INFO] Rebuilding and starting previous version"
docker compose -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" up -d --build

if [[ -n "${BASE_URL}" ]]; then
  echo "[INFO] Verify health"
  curl -fsS "${BASE_URL}/api/health/live"
  echo
  curl -fsS "${BASE_URL}/api/health/ready"
  echo

  echo "[INFO] Run smoke test"
  SMOKE_BASE_URL="${BASE_URL}" ./.venv/bin/python scripts/smoke_ai_video.py
else
  echo "[WARN] BASE_URL tidak diberikan. Jalankan health/smoke manual."
fi

echo "[OK] Rollback selesai."
