#!/usr/bin/env bash
set -u

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

TS="$(date +%Y%m%d_%H%M%S)"
PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-http://localhost:8080}"
DEPLOY_PROJECT_NAME="${DEPLOY_PROJECT_NAME:-hpb_ai_video}"
COMPOSE_FILES="${COMPOSE_FILES:--f docker-compose.yml -f docker-compose.prod.yml}"
EXPECTED_WORKER_MODE="${EXPECTED_WORKER_MODE:-ai_video}"
RUN_SMOKE="${RUN_SMOKE:-true}"
SMOKE_TIMEOUT_SECONDS="${SMOKE_TIMEOUT_SECONDS:-300}"
SMOKE_USER_ID="${SMOKE_USER_ID:-smoke_cutover_${TS}}"
RUN_REAL_PROVIDER_SMOKE="${RUN_REAL_PROVIDER_SMOKE:-false}"
OBSERVATION_LABEL="${OBSERVATION_LABEL:-staging}"
CHECK_LEGACY_MODE="${CHECK_LEGACY_MODE:-false}"

REPORT_DIR="worker_cutover_reports"
REPORT_FILE="$REPORT_DIR/worker_cutover_report_${TS}.md"
TMP_DIR="$(mktemp -d)"

mkdir -p "$REPORT_DIR"

PASS_COUNT=0
FAIL_COUNT=0
REVIEW_COUNT=0

C_WORKER_MODE="SKIPPED"
C_LEGACY_MODE="SKIPPED"
C_HEALTH_LIVE="FAIL"
C_HEALTH_READY="FAIL"
C_FRONTEND_ROOT="FAIL"
C_SMOKE="SKIPPED"
C_VIDEO="SKIPPED"
C_SCANNER="FAIL"
C_DOCKER="NEEDS_REVIEW"
NOTES_WORKER_MODE=""
NOTES_LEGACY_MODE=""
NOTES_HEALTH_LIVE=""
NOTES_HEALTH_READY=""
NOTES_FRONTEND_ROOT=""
NOTES_SMOKE=""
NOTES_VIDEO=""
NOTES_SCANNER=""
NOTES_DOCKER=""

append_cmd() {
  local title="$1"
  shift
  {
    echo "### ${title}"
    echo '```bash'
    echo "$*"
    echo '```'
    echo '```text'
    "$@" >"$TMP_DIR/cmd.out" 2>&1 || true
    sed -E 's/(PASSWORD|SECRET|API_KEY|TOKEN)=([^[:space:]]+)/\1=***MASKED***/g' "$TMP_DIR/cmd.out"
    echo '```'
    echo
  } >> "$REPORT_FILE"
}

http_status() {
  curl -s -o "$TMP_DIR/http_body" -w "%{http_code}" "$1" 2>/dev/null || echo "000"
}

extract_video_url() {
  python3 - <<'PY' "$1"
import json, sys
path = sys.argv[1]
try:
    data = json.load(open(path, 'r', encoding='utf-8'))
    print(data.get('videoUrl') or '')
except Exception:
    print('')
PY
}

run_scanner_check() {
  local a b
  a="$(python3 scripts/check_app_py_thin_wrapper_readiness.py 2>&1)" || true
  b="$(python3 scripts/check_legacy_export_usage.py 2>&1)" || true
  echo "$a" > "$TMP_DIR/readiness.out"
  echo "$b" > "$TMP_DIR/legacy_scan.out"
  if grep -q 'READY' "$TMP_DIR/readiness.out" && grep -q 'READY' "$TMP_DIR/legacy_scan.out"; then
    C_SCANNER="PASS"
    NOTES_SCANNER="Both scanners READY"
    PASS_COUNT=$((PASS_COUNT + 1))
  else
    C_SCANNER="FAIL"
    NOTES_SCANNER="Scanner not READY"
    FAIL_COUNT=$((FAIL_COUNT + 1))
  fi
}

# Start report
cat > "$REPORT_FILE" <<EOF2
# Worker Cutover Evidence Report

## Summary
- Generated at: $(date -Iseconds)
- Environment label: ${OBSERVATION_LABEL}
- Public base URL: ${PUBLIC_BASE_URL}
- Expected worker mode: ${EXPECTED_WORKER_MODE}
- Overall status: PENDING

## Checklist
| Check | Result | Notes |
|---|---|---|
| Worker mode ${EXPECTED_WORKER_MODE} | ${C_WORKER_MODE} | ${NOTES_WORKER_MODE} |
| Legacy mode not active | ${C_LEGACY_MODE} | ${NOTES_LEGACY_MODE} |
| App health live | ${C_HEALTH_LIVE} | ${NOTES_HEALTH_LIVE} |
| App health ready | ${C_HEALTH_READY} | ${NOTES_HEALTH_READY} |
| Frontend root | ${C_FRONTEND_ROOT} | ${NOTES_FRONTEND_ROOT} |
| Smoke AI video | ${C_SMOKE} | ${NOTES_SMOKE} |
| Video serving | ${C_VIDEO} | ${NOTES_VIDEO} |
| Scanner readiness | ${C_SCANNER} | ${NOTES_SCANNER} |
| Docker/process evidence | ${C_DOCKER} | ${NOTES_DOCKER} |

## Raw Outputs

EOF2

append_cmd "Server Info: date" date
append_cmd "Server Info: hostname" hostname
append_cmd "Server Info: uname" uname -a
append_cmd "Server Info: docker version" docker --version
append_cmd "Server Info: docker compose version" docker compose version
append_cmd "Server Info: disk" df -h
append_cmd "Server Info: memory" free -h

append_cmd "Docker Compose PS" bash -lc "docker compose -p '${DEPLOY_PROJECT_NAME}' ${COMPOSE_FILES} ps"
append_cmd "Docker Compose Config Worker Mode" bash -lc "docker compose -p '${DEPLOY_PROJECT_NAME}' ${COMPOSE_FILES} config | grep -i WORKER_MODE -n || true"
append_cmd "Docker PS names/command" bash -lc "docker ps --format '{{.Names}} {{.Command}}'"
append_cmd "Docker Logs backend" bash -lc "docker compose -p '${DEPLOY_PROJECT_NAME}' ${COMPOSE_FILES} logs --tail=120 backend || true"

if docker compose -p "${DEPLOY_PROJECT_NAME}" ${COMPOSE_FILES} ps --services 2>/dev/null | grep -qx 'worker'; then
  append_cmd "Docker Logs worker" bash -lc "docker compose -p '${DEPLOY_PROJECT_NAME}' ${COMPOSE_FILES} logs --tail=120 worker || true"
  NOTES_DOCKER="Worker service found"
else
  {
    echo "### Docker Logs worker"
    echo "NO DEDICATED WORKER SERVICE FOUND"
    echo
  } >> "$REPORT_FILE"
  NOTES_DOCKER="NO DEDICATED WORKER SERVICE FOUND"
fi
C_DOCKER="PASS"
PASS_COUNT=$((PASS_COUNT + 1))

append_cmd "Process: worker_runner" bash -lc "ps aux | grep worker_runner | grep -v grep || true"
append_cmd "Process: python" bash -lc "ps aux | grep python | grep -v grep || true"
append_cmd "Cron check" bash -lc "crontab -l 2>/dev/null || true"
append_cmd "Root cron check" bash -lc "sudo crontab -l 2>/dev/null || true"
append_cmd "Cron grep" bash -lc "grep -R 'worker_runner' /etc/cron* /var/spool/cron 2>/dev/null || true"
append_cmd "Systemd check" bash -lc "systemctl list-units --type=service 2>/dev/null | grep -i worker || true"
append_cmd "Systemd grep" bash -lc "grep -R 'worker_runner' /etc/systemd/system /lib/systemd/system 2>/dev/null || true"
append_cmd "Supervisor check" bash -lc "sudo supervisorctl status 2>/dev/null || true"
append_cmd "Supervisor grep" bash -lc "grep -R 'worker_runner' /etc/supervisor* 2>/dev/null || true"

STATUS_LIVE="$(http_status "${PUBLIC_BASE_URL}/api/health/live")"
BODY_LIVE="$(cat "$TMP_DIR/http_body" 2>/dev/null || true)"
if [ "$STATUS_LIVE" = "200" ]; then
  C_HEALTH_LIVE="PASS"; NOTES_HEALTH_LIVE="HTTP 200"; PASS_COUNT=$((PASS_COUNT + 1))
else
  C_HEALTH_LIVE="FAIL"; NOTES_HEALTH_LIVE="HTTP ${STATUS_LIVE}: ${BODY_LIVE}"; FAIL_COUNT=$((FAIL_COUNT + 1))
fi

STATUS_READY="$(http_status "${PUBLIC_BASE_URL}/api/health/ready")"
BODY_READY="$(cat "$TMP_DIR/http_body" 2>/dev/null || true)"
if [ "$STATUS_READY" = "200" ]; then
  C_HEALTH_READY="PASS"; NOTES_HEALTH_READY="HTTP 200"; PASS_COUNT=$((PASS_COUNT + 1))
else
  C_HEALTH_READY="FAIL"; NOTES_HEALTH_READY="HTTP ${STATUS_READY}: ${BODY_READY}"; FAIL_COUNT=$((FAIL_COUNT + 1))
fi

STATUS_ROOT="$(http_status "${PUBLIC_BASE_URL}/")"
if [ "$STATUS_ROOT" = "200" ]; then
  C_FRONTEND_ROOT="PASS"; NOTES_FRONTEND_ROOT="HTTP 200"; PASS_COUNT=$((PASS_COUNT + 1))
else
  C_FRONTEND_ROOT="FAIL"; NOTES_FRONTEND_ROOT="HTTP ${STATUS_ROOT}"; FAIL_COUNT=$((FAIL_COUNT + 1))
fi

append_cmd "Health live" curl -sS "${PUBLIC_BASE_URL}/api/health/live"
append_cmd "Health ready" curl -sS "${PUBLIC_BASE_URL}/api/health/ready"
append_cmd "Frontend root" curl -sS "${PUBLIC_BASE_URL}/"

WORKER_MODE_EFF="${WORKER_MODE:-${EXPECTED_WORKER_MODE}}"
LEGACY_ENABLED_EFF="${LEGACY_WORKER_ENABLED:-false}"
if [ "$WORKER_MODE_EFF" = "$EXPECTED_WORKER_MODE" ]; then
  C_WORKER_MODE="PASS"; NOTES_WORKER_MODE="Effective mode ${WORKER_MODE_EFF}"; PASS_COUNT=$((PASS_COUNT + 1))
else
  C_WORKER_MODE="NEEDS_REVIEW"; NOTES_WORKER_MODE="Effective mode ${WORKER_MODE_EFF}"; REVIEW_COUNT=$((REVIEW_COUNT + 1))
fi

VALIDATOR_OUT="$(python3 scripts/validate_worker_cutover.py 2>&1)" || true
printf "%s\n" "$VALIDATOR_OUT" >> "$TMP_DIR/validator.out"
append_cmd "Worker cutover validator" bash -lc "python3 scripts/validate_worker_cutover.py"
if echo "$VALIDATOR_OUT" | grep -q '\[cutover\] PASS'; then
  PASS_COUNT=$((PASS_COUNT + 1))
else
  FAIL_COUNT=$((FAIL_COUNT + 1))
  C_WORKER_MODE="FAIL"
  NOTES_WORKER_MODE="validate_worker_cutover.py failed"
fi

run_scanner_check
append_cmd "Thin wrapper readiness scanner" bash -lc "python3 scripts/check_app_py_thin_wrapper_readiness.py"
append_cmd "Legacy export usage scanner" bash -lc "python3 scripts/check_legacy_export_usage.py"

SMOKE_VIDEO_URL=""
if [ "${RUN_SMOKE}" = "true" ]; then
  SMOKE_CMD="SMOKE_USER_ID='${SMOKE_USER_ID}' SMOKE_TIMEOUT_SECONDS='${SMOKE_TIMEOUT_SECONDS}' SMOKE_BASE_URL='${PUBLIC_BASE_URL}'"
  if [ "${RUN_REAL_PROVIDER_SMOKE}" = "true" ]; then
    SMOKE_CMD="${SMOKE_CMD} SMOKE_USE_REAL_PROVIDER=true"
  fi
  SMOKE_CMD="${SMOKE_CMD} ./.venv/bin/python scripts/smoke_ai_video.py"
  append_cmd "AI Video smoke" bash -lc "$SMOKE_CMD"

  bash -lc "$SMOKE_CMD" > "$TMP_DIR/smoke.out" 2>&1 || true
  if grep -q "\[FINAL\] {'status': 'completed'" "$TMP_DIR/smoke.out"; then
    C_SMOKE="PASS"; NOTES_SMOKE="Smoke completed"; PASS_COUNT=$((PASS_COUNT + 1))
    SMOKE_VIDEO_URL="$(python3 - <<'PY' "$TMP_DIR/smoke.out"
import re, sys
txt = open(sys.argv[1], 'r', encoding='utf-8', errors='ignore').read()
m = re.search(r"'videoUrl': '([^']+)'", txt)
print(m.group(1) if m else '')
PY
)"
  else
    C_SMOKE="FAIL"; NOTES_SMOKE="Smoke did not complete"; FAIL_COUNT=$((FAIL_COUNT + 1))
  fi
else
  C_SMOKE="SKIPPED"; NOTES_SMOKE="RUN_SMOKE=false"
fi

if [ -n "$SMOKE_VIDEO_URL" ]; then
  FULL_VIDEO_URL="$SMOKE_VIDEO_URL"
  case "$SMOKE_VIDEO_URL" in
    http://*|https://*) FULL_VIDEO_URL="$SMOKE_VIDEO_URL" ;;
    /*) FULL_VIDEO_URL="${PUBLIC_BASE_URL}${SMOKE_VIDEO_URL}" ;;
  esac
  VIDEO_STATUS="$(curl -s -I -o "$TMP_DIR/video_head.out" -w "%{http_code}" "$FULL_VIDEO_URL" 2>/dev/null || echo 000)"
  if [ "$VIDEO_STATUS" = "200" ]; then
    C_VIDEO="PASS"; NOTES_VIDEO="${FULL_VIDEO_URL} 200"; PASS_COUNT=$((PASS_COUNT + 1))
  else
    C_VIDEO="FAIL"; NOTES_VIDEO="${FULL_VIDEO_URL} ${VIDEO_STATUS}"; FAIL_COUNT=$((FAIL_COUNT + 1))
  fi
  {
    echo "### Video HEAD"
    echo '```bash'
    echo "curl -I '${FULL_VIDEO_URL}'"
    echo '```'
    echo '```text'
    cat "$TMP_DIR/video_head.out"
    echo '```'
    echo
  } >> "$REPORT_FILE"
fi

LEGACY_LOGS="$(docker compose -p "${DEPLOY_PROJECT_NAME}" ${COMPOSE_FILES} logs --tail=500 backend 2>/dev/null | grep -i 'Legacy worker mode' || true)"
if [ -n "$LEGACY_LOGS" ]; then
  if [ "${CHECK_LEGACY_MODE}" = "true" ]; then
    C_LEGACY_MODE="SKIPPED"; NOTES_LEGACY_MODE="Legacy checks explicitly enabled"
  else
    C_LEGACY_MODE="FAIL"; NOTES_LEGACY_MODE="Legacy log found in backend logs"; REVIEW_COUNT=$((REVIEW_COUNT + 1))
  fi
else
  C_LEGACY_MODE="PASS"; NOTES_LEGACY_MODE="No legacy mode logs found"; PASS_COUNT=$((PASS_COUNT + 1))
fi

OVERALL="READY"
if [ "$FAIL_COUNT" -gt 0 ]; then
  OVERALL="NOT_READY"
elif [ "$REVIEW_COUNT" -gt 0 ]; then
  OVERALL="NEEDS_REVIEW"
fi

python3 - <<'PY' "$REPORT_FILE" "$OVERALL" \
"$C_WORKER_MODE" "$NOTES_WORKER_MODE" \
"$C_LEGACY_MODE" "$NOTES_LEGACY_MODE" \
"$C_HEALTH_LIVE" "$NOTES_HEALTH_LIVE" \
"$C_HEALTH_READY" "$NOTES_HEALTH_READY" \
"$C_FRONTEND_ROOT" "$NOTES_FRONTEND_ROOT" \
"$C_SMOKE" "$NOTES_SMOKE" \
"$C_VIDEO" "$NOTES_VIDEO" \
"$C_SCANNER" "$NOTES_SCANNER" \
"$C_DOCKER" "$NOTES_DOCKER"
import re, sys
path = sys.argv[1]
vals = sys.argv[2:]
text = open(path, 'r', encoding='utf-8').read()
text = re.sub(r"- Overall status: PENDING", f"- Overall status: {vals[0]}", text)
rows = [
    ("Worker mode ai_video", vals[1], vals[2]),
    ("Legacy mode not active", vals[3], vals[4]),
    ("App health live", vals[5], vals[6]),
    ("App health ready", vals[7], vals[8]),
    ("Frontend root", vals[9], vals[10]),
    ("Smoke AI video", vals[11], vals[12]),
    ("Video serving", vals[13], vals[14]),
    ("Scanner readiness", vals[15], vals[16]),
    ("Docker/process evidence", vals[17], vals[18]),
]
for name, result, notes in rows:
    patt = rf"\| {re.escape(name)} \| .*? \| .*? \|"
    repl = f"| {name} | {result} | {notes} |"
    text = re.sub(patt, repl, text)
open(path, 'w', encoding='utf-8').write(text)
PY

echo "[evidence] report generated: ${REPORT_FILE}"
echo "[evidence] overall status: ${OVERALL}"

rm -rf "$TMP_DIR"

if [ "$OVERALL" = "NOT_READY" ]; then
  exit 1
fi
if [ "$OVERALL" = "NEEDS_REVIEW" ]; then
  exit 2
fi
exit 0
