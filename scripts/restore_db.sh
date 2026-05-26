#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup_file.sql.gz|backup_file.sql>"
  exit 1
fi

BACKUP_FILE="$1"
if [[ ! -f "${BACKUP_FILE}" ]]; then
  echo "[ERROR] Backup file not found: ${BACKUP_FILE}"
  exit 1
fi

PROJECT_NAME="${DEPLOY_PROJECT_NAME:-hpb_ai_video}"
COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.prod.yml)

echo "[WARN] This will overwrite current database data."
read -r -p "Type 'RESTORE' to continue: " CONFIRM
if [[ "${CONFIRM}" != "RESTORE" ]]; then
  echo "[INFO] Restore cancelled."
  exit 1
fi

if [[ "${BACKUP_FILE}" == *.gz ]]; then
  zcat "${BACKUP_FILE}" | docker compose -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" exec -T db \
    sh -lc 'psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}"'
else
  cat "${BACKUP_FILE}" | docker compose -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" exec -T db \
    sh -lc 'psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}"'
fi

echo "[OK] Restore completed from: ${BACKUP_FILE}"
