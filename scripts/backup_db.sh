#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="${DEPLOY_PROJECT_NAME:-hpb_ai_video}"
COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.prod.yml)
BACKUP_DIR="${BACKUP_DIR:-backups}"
TS="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/ai_video_db_${TS}.sql.gz"

mkdir -p "${BACKUP_DIR}"

echo "[INFO] Creating backup: ${OUT_FILE}"
docker compose -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" exec -T db \
  sh -lc 'pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}"' | gzip > "${OUT_FILE}"

echo "[OK] Backup created: ${OUT_FILE}"
