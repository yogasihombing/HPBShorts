#!/usr/bin/env bash
set -euo pipefail

APP_DOMAIN="${APP_DOMAIN:-app.your-domain.com}"
PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-https://app.your-domain.com}"
DEPLOY_PROJECT_NAME="${DEPLOY_PROJECT_NAME:-hpb_ai_video}"
COMPOSE_FILES="${COMPOSE_FILES:--f docker-compose.yml -f docker-compose.prod.yml}"
RUN_REAL_PROVIDER_SMOKE="${RUN_REAL_PROVIDER_SMOKE:-false}"
RUN_BACKUP_CHECK="${RUN_BACKUP_CHECK:-true}"
RUN_CERTBOT_DRY_RUN="${RUN_CERTBOT_DRY_RUN:-false}"
SMOKE_TIMEOUT_SECONDS="${SMOKE_TIMEOUT_SECONDS:-300}"

REPORT_DIR="go_live_reports"
TS="$(date +%Y%m%d_%H%M%S)"
REPORT_FILE="${REPORT_DIR}/go_live_report_${TS}.md"
TMP_DIR="$(mktemp -d)"

mkdir -p "${REPORT_DIR}"
trap 'rm -rf "${TMP_DIR}"' EXIT

# checklist states
DNS_RESOLVES="SKIPPED"; DNS_NOTES=""
DOCKER_STACK="SKIPPED"; DOCKER_NOTES=""
INTERNAL_LIVE="SKIPPED"; INTERNAL_LIVE_NOTES=""
INTERNAL_READY="SKIPPED"; INTERNAL_READY_NOTES=""
PUBLIC_LIVE="SKIPPED"; PUBLIC_LIVE_NOTES=""
PUBLIC_READY="SKIPPED"; PUBLIC_READY_NOTES=""
FALLBACK_SMOKE="SKIPPED"; FALLBACK_SMOKE_NOTES=""
REAL_PROVIDER_SMOKE="SKIPPED"; REAL_PROVIDER_SMOKE_NOTES=""
BACKUP_CHECK="SKIPPED"; BACKUP_CHECK_NOTES=""
CERTBOT_CHECK="SKIPPED"; CERTBOT_CHECK_NOTES=""
ENV_VALIDATION="SKIPPED"; ENV_VALIDATION_NOTES=""

mask_sensitive() {
  sed -E \
    -e 's/(AI_VIDEO_PROVIDER_API_KEY=).*/\1****/g' \
    -e 's/(ADMIN_API_KEY=).*/\1****/g' \
    -e 's/(AI_VIDEO_STORAGE_SECRET_ACCESS_KEY=).*/\1****/g' \
    -e 's/(AI_VIDEO_WEBHOOK_SECRET=).*/\1****/g' \
    -e 's/(POSTGRES_PASSWORD=).*/\1****/g' \
    -e 's/(password=)[^& ]+/\1****/Ig' \
    -e 's/([A-Za-z0-9_\/-]{4})[A-Za-z0-9_\/-]{4,}([A-Za-z0-9_\/-]{4})/\1****\2/g'
}

run_capture() {
  # $1 key, $2 command
  local key="$1"
  local cmd="$2"
  local out_file="${TMP_DIR}/${key}.txt"
  if bash -lc "$cmd" >"${out_file}" 2>&1; then
    echo "PASS" >"${TMP_DIR}/${key}.status"
  else
    echo "FAIL" >"${TMP_DIR}/${key}.status"
  fi
}

status_of() { cat "${TMP_DIR}/$1.status" 2>/dev/null || echo "SKIPPED"; }

add_output_section() {
  local title="$1"
  local key="$2"
  {
    echo "### ${title}"
    echo '```text'
    if [ -f "${TMP_DIR}/${key}.txt" ]; then
      mask_sensitive < "${TMP_DIR}/${key}.txt"
    else
      echo "(no output)"
    fi
    echo '```'
    echo
  } >>"${REPORT_FILE}"
}

extract_smoke_summary() {
  local key="$1"
  local final_line
  final_line="$(grep -E '^\[FINAL\]' "${TMP_DIR}/${key}.txt" 2>/dev/null | tail -n1 || true)"
  if [ -n "$final_line" ]; then
    echo "$final_line" | mask_sensitive
  else
    echo "No [FINAL] line found"
  fi
}

# Server info
run_capture server_date "date"
run_capture server_hostname "hostname"
run_capture server_uname "uname -a"
run_capture server_lsb "command -v lsb_release >/dev/null && lsb_release -a || echo 'lsb_release not available'"
run_capture server_free "free -h"
run_capture server_df "df -h"
run_capture server_docker_ver "docker --version"
run_capture server_compose_ver "docker compose version"
run_capture server_nginx_ver "nginx -v"
run_capture server_ufw "command -v ufw >/dev/null && sudo ufw status || echo 'ufw not available or sudo denied'"
run_capture server_ss "ss -tulpn"

# DNS checks
run_capture dns_dig "command -v dig >/dev/null && dig +short ${APP_DOMAIN} || echo 'dig not available'"
run_capture dns_nslookup "command -v nslookup >/dev/null && nslookup ${APP_DOMAIN} || echo 'nslookup not available'"
run_capture dns_http_head "curl -I --max-time 20 http://${APP_DOMAIN}"
run_capture dns_https_head "curl -I --max-time 20 https://${APP_DOMAIN}"

if [ "$(status_of dns_dig)" = "PASS" ] || [ "$(status_of dns_nslookup)" = "PASS" ]; then
  DNS_RESOLVES="PASS"; DNS_NOTES="dig/nslookup executed"
else
  DNS_RESOLVES="FAIL"; DNS_NOTES="dns tools failed or unavailable"
fi

# Docker checks
run_capture docker_ps "docker compose -p ${DEPLOY_PROJECT_NAME} ${COMPOSE_FILES} ps"
run_capture docker_logs_backend "docker compose -p ${DEPLOY_PROJECT_NAME} ${COMPOSE_FILES} logs --tail=80 backend"
run_capture docker_logs_nginx "docker compose -p ${DEPLOY_PROJECT_NAME} ${COMPOSE_FILES} logs --tail=80 nginx"
run_capture docker_logs_db "docker compose -p ${DEPLOY_PROJECT_NAME} ${COMPOSE_FILES} logs --tail=80 db"

if [ "$(status_of docker_ps)" = "PASS" ]; then
  DOCKER_STACK="PASS"; DOCKER_NOTES="compose ps ok"
else
  DOCKER_STACK="FAIL"; DOCKER_NOTES="compose ps failed"
fi

# Internal health
run_capture int_live "curl -sS --max-time 20 http://127.0.0.1:8080/api/health/live"
run_capture int_ready "curl -sS --max-time 20 http://127.0.0.1:8080/api/health/ready"
run_capture int_root "curl -I --max-time 20 http://127.0.0.1:8080/"

if [ "$(status_of int_live)" = "PASS" ] && grep -q '"status":"ok"' "${TMP_DIR}/int_live.txt" 2>/dev/null; then
  INTERNAL_LIVE="PASS"; INTERNAL_LIVE_NOTES="health live ok"
else
  INTERNAL_LIVE="FAIL"; INTERNAL_LIVE_NOTES="live failed"
fi

if [ "$(status_of int_ready)" = "PASS" ] && grep -q '"status":"ok"' "${TMP_DIR}/int_ready.txt" 2>/dev/null; then
  INTERNAL_READY="PASS"; INTERNAL_READY_NOTES="health ready ok"
else
  INTERNAL_READY="FAIL"; INTERNAL_READY_NOTES="ready failed"
fi

# Public health
run_capture pub_live "curl -sS --max-time 20 ${PUBLIC_BASE_URL}/api/health/live"
run_capture pub_ready "curl -sS --max-time 20 ${PUBLIC_BASE_URL}/api/health/ready"
run_capture pub_root "curl -I --max-time 20 ${PUBLIC_BASE_URL}/"

if [ "$(status_of pub_live)" = "PASS" ] && grep -q '"status":"ok"' "${TMP_DIR}/pub_live.txt" 2>/dev/null; then
  PUBLIC_LIVE="PASS"; PUBLIC_LIVE_NOTES="public live ok"
else
  PUBLIC_LIVE="FAIL"; PUBLIC_LIVE_NOTES="public live failed"
fi

if [ "$(status_of pub_ready)" = "PASS" ] && grep -q '"status":"ok"' "${TMP_DIR}/pub_ready.txt" 2>/dev/null; then
  PUBLIC_READY="PASS"; PUBLIC_READY_NOTES="public ready ok"
else
  PUBLIC_READY="FAIL"; PUBLIC_READY_NOTES="public ready failed"
fi

# Fallback smoke
run_capture smoke_fallback "SMOKE_BASE_URL=${PUBLIC_BASE_URL} SMOKE_TIMEOUT_SECONDS=${SMOKE_TIMEOUT_SECONDS} ./.venv/bin/python scripts/smoke_ai_video.py"
if [ "$(status_of smoke_fallback)" = "PASS" ]; then
  FALLBACK_SMOKE="PASS"; FALLBACK_SMOKE_NOTES="$(extract_smoke_summary smoke_fallback)"
else
  FALLBACK_SMOKE="FAIL"; FALLBACK_SMOKE_NOTES="$(extract_smoke_summary smoke_fallback)"
fi

# Real provider smoke (optional)
if [ "${RUN_REAL_PROVIDER_SMOKE}" = "true" ]; then
  run_capture smoke_real "SMOKE_BASE_URL=${PUBLIC_BASE_URL} SMOKE_USE_REAL_PROVIDER=true SMOKE_TIMEOUT_SECONDS=600 ./.venv/bin/python scripts/smoke_ai_video.py"
  if [ "$(status_of smoke_real)" = "PASS" ]; then
    REAL_PROVIDER_SMOKE="PASS"; REAL_PROVIDER_SMOKE_NOTES="$(extract_smoke_summary smoke_real)"
  else
    REAL_PROVIDER_SMOKE="FAIL"; REAL_PROVIDER_SMOKE_NOTES="$(extract_smoke_summary smoke_real)"
  fi
else
  REAL_PROVIDER_SMOKE="SKIPPED"; REAL_PROVIDER_SMOKE_NOTES="SKIPPED - RUN_REAL_PROVIDER_SMOKE=false"
fi

# Backup check (optional)
if [ "${RUN_BACKUP_CHECK}" = "true" ]; then
  run_capture backup_run "./scripts/backup_db.sh"
  run_capture backup_latest "ls -1t backups/*.sql.gz 2>/dev/null | head -n1"
  latest_backup="$(cat "${TMP_DIR}/backup_latest.txt" 2>/dev/null || true)"
  if [ -n "${latest_backup}" ]; then
    run_capture backup_gzip_test "gzip -t ${latest_backup}"
  else
    echo "FAIL" > "${TMP_DIR}/backup_gzip_test.status"
    echo "No backup file found" > "${TMP_DIR}/backup_gzip_test.txt"
  fi

  if [ "$(status_of backup_run)" = "PASS" ] && [ "$(status_of backup_gzip_test)" = "PASS" ]; then
    BACKUP_CHECK="PASS"; BACKUP_CHECK_NOTES="backup ok: ${latest_backup}"
  else
    BACKUP_CHECK="FAIL"; BACKUP_CHECK_NOTES="backup run/gzip test failed"
  fi
else
  BACKUP_CHECK="SKIPPED"; BACKUP_CHECK_NOTES="SKIPPED - RUN_BACKUP_CHECK=false"
fi

# Certbot/Nginx status (best-effort)
run_capture certbot_certs "command -v certbot >/dev/null && sudo certbot certificates || echo 'certbot unavailable or sudo denied'"
if [ "${RUN_CERTBOT_DRY_RUN}" = "true" ]; then
  run_capture certbot_renew "command -v certbot >/dev/null && sudo certbot renew --dry-run || echo 'certbot renew dry-run failed/unavailable'"
else
  echo "SKIPPED" >"${TMP_DIR}/certbot_renew.status"
  echo "SKIPPED - RUN_CERTBOT_DRY_RUN=false" >"${TMP_DIR}/certbot_renew.txt"
fi
run_capture systemctl_nginx "sudo systemctl status nginx --no-pager || echo 'systemctl/sudo denied'"

if [ "$(status_of certbot_certs)" = "PASS" ] || [ "$(status_of systemctl_nginx)" = "PASS" ]; then
  CERTBOT_CHECK="PASS"; CERTBOT_CHECK_NOTES="certbot/systemctl command executed"
else
  CERTBOT_CHECK="SKIPPED"; CERTBOT_CHECK_NOTES="sudo/certbot not available"
fi

# Env validation
run_capture env_validation "python3 scripts/validate_production_env.py"
if [ "$(status_of env_validation)" = "PASS" ]; then
  ENV_VALIDATION="PASS"; ENV_VALIDATION_NOTES="production env valid"
else
  ENV_VALIDATION="FAIL"; ENV_VALIDATION_NOTES="validate_production_env.py failed"
fi

# Final recommendation
OVERALL="READY"
if [ "${ENV_VALIDATION}" != "PASS" ] || \
   [ "${DOCKER_STACK}" != "PASS" ] || \
   [ "${INTERNAL_READY}" != "PASS" ] || \
   [ "${PUBLIC_READY}" != "PASS" ] || \
   [ "${FALLBACK_SMOKE}" != "PASS" ] || \
   [ "${BACKUP_CHECK}" = "FAIL" ]; then
  OVERALL="NOT READY"
elif [ "${REAL_PROVIDER_SMOKE}" = "SKIPPED" ]; then
  OVERALL="NEEDS REVIEW"
elif [ "${REAL_PROVIDER_SMOKE}" = "FAIL" ]; then
  OVERALL="NEEDS REVIEW"
  REAL_PROVIDER_SMOKE_NOTES="App infra ready, provider not ready. ${REAL_PROVIDER_SMOKE_NOTES}"
fi

# Build report
{
  echo "# Go-Live Evidence Report"
  echo
  echo "## Summary"
  echo "- Generated at: $(date -Iseconds)"
  echo "- Server: $(hostname)"
  echo "- Domain: ${APP_DOMAIN}"
  echo "- Public base URL: ${PUBLIC_BASE_URL}"
  echo "- Overall status: ${OVERALL}"
  echo
  echo "## Checklist Result"
  echo "| Check | Result | Notes |"
  echo "|---|---|---|"
  echo "| DNS resolves | ${DNS_RESOLVES} | ${DNS_NOTES} |"
  echo "| Docker stack running | ${DOCKER_STACK} | ${DOCKER_NOTES} |"
  echo "| Internal health live | ${INTERNAL_LIVE} | ${INTERNAL_LIVE_NOTES} |"
  echo "| Internal health ready | ${INTERNAL_READY} | ${INTERNAL_READY_NOTES} |"
  echo "| Public HTTPS live | ${PUBLIC_LIVE} | ${PUBLIC_LIVE_NOTES} |"
  echo "| Public HTTPS ready | ${PUBLIC_READY} | ${PUBLIC_READY_NOTES} |"
  echo "| Fallback smoke | ${FALLBACK_SMOKE} | ${FALLBACK_SMOKE_NOTES} |"
  echo "| Real provider smoke | ${REAL_PROVIDER_SMOKE} | ${REAL_PROVIDER_SMOKE_NOTES} |"
  echo "| Backup check | ${BACKUP_CHECK} | ${BACKUP_CHECK_NOTES} |"
  echo "| Certbot check | ${CERTBOT_CHECK} | ${CERTBOT_CHECK_NOTES} |"
  echo "| Env validation | ${ENV_VALIDATION} | ${ENV_VALIDATION_NOTES} |"
  echo
  echo "## Raw Command Outputs"
  echo
} >"${REPORT_FILE}"

add_output_section "date" "server_date"
add_output_section "hostname" "server_hostname"
add_output_section "uname -a" "server_uname"
add_output_section "lsb_release -a" "server_lsb"
add_output_section "free -h" "server_free"
add_output_section "df -h" "server_df"
add_output_section "docker --version" "server_docker_ver"
add_output_section "docker compose version" "server_compose_ver"
add_output_section "nginx -v" "server_nginx_ver"
add_output_section "ufw status" "server_ufw"
add_output_section "ss -tulpn" "server_ss"
add_output_section "dig" "dns_dig"
add_output_section "nslookup" "dns_nslookup"
add_output_section "curl -I http domain" "dns_http_head"
add_output_section "curl -I https domain" "dns_https_head"
add_output_section "docker compose ps" "docker_ps"
add_output_section "docker logs backend" "docker_logs_backend"
add_output_section "docker logs nginx" "docker_logs_nginx"
add_output_section "docker logs db" "docker_logs_db"
add_output_section "internal live" "int_live"
add_output_section "internal ready" "int_ready"
add_output_section "internal root" "int_root"
add_output_section "public live" "pub_live"
add_output_section "public ready" "pub_ready"
add_output_section "public root" "pub_root"
add_output_section "fallback smoke" "smoke_fallback"
if [ "${RUN_REAL_PROVIDER_SMOKE}" = "true" ]; then
  add_output_section "real provider smoke" "smoke_real"
fi
if [ "${RUN_BACKUP_CHECK}" = "true" ]; then
  add_output_section "backup run" "backup_run"
  add_output_section "backup latest" "backup_latest"
  add_output_section "backup gzip test" "backup_gzip_test"
fi
add_output_section "certbot certificates" "certbot_certs"
add_output_section "certbot renew --dry-run" "certbot_renew"
add_output_section "systemctl status nginx" "systemctl_nginx"
add_output_section "env validation" "env_validation"

{
  echo "## Final Recommendation"
  echo
  if [ "${OVERALL}" = "READY" ]; then
    echo "READY - seluruh critical check PASS."
  elif [ "${OVERALL}" = "NEEDS REVIEW" ]; then
    echo "NEEDS REVIEW - infra siap, tetapi real provider belum tervalidasi penuh atau di-skip."
  else
    echo "NOT READY - terdapat critical check yang gagal."
  fi
  echo
} >>"${REPORT_FILE}"

echo "Report generated: ${REPORT_FILE}"
echo "Overall status: ${OVERALL}"
