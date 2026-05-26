#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="${PROJECT_NAME:-hpb_ai_video}"
KEEP_STACK="${KEEP_STACK:-false}"
COMPOSE="docker compose -p ${PROJECT_NAME} -f docker-compose.yml -f docker-compose.prod.yml"

echo "[0/10] Checking approximate Docker context size"
CONTEXT_BYTES=$(tar -cf - --exclude-from=.dockerignore . | wc -c | tr -d ' ')
CONTEXT_MB=$(( CONTEXT_BYTES / 1024 / 1024 ))
echo "Approx build context: ${CONTEXT_MB} MB"

echo "[1/10] Bringing down old stack"
${COMPOSE} down --remove-orphans || true

echo "[2/10] Building images"
${COMPOSE} build

echo "[3/10] Starting stack"
${COMPOSE} up -d

echo "[4/10] Waiting for services"
sleep 10

for i in {1..30}; do
  if curl -fsS "http://localhost:8080/api/health/live" >/dev/null; then
    break
  fi
  echo "Waiting health/live... attempt ${i}"
  sleep 3
done

echo "[5/10] health/live"
curl -fsS "http://localhost:8080/api/health/live" && echo

echo "[6/10] health/ready"
curl -fsS "http://localhost:8080/api/health/ready" && echo

echo "[7/10] smoke test"
SMOKE_BASE_URL="http://localhost:8080" python3 scripts/smoke_ai_video.py

echo "[8/10] compose ps"
${COMPOSE} ps

echo "[9/10] SUCCESS"

if [[ "${KEEP_STACK}" != "true" ]]; then
  echo "[10/10] Shutting down stack"
  ${COMPOSE} down --remove-orphans
else
  echo "[10/10] KEEP_STACK=true, stack left running"
fi
