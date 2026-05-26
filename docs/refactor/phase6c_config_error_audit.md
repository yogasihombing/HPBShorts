# Phase 6C Audit - Config & Error Core

## Environment Variable Usage Audit

### In `app.py` (runtime source of truth saat ini)
- Core app/runtime:
  - `APP_ENV`
  - `PUBLIC_BASE_URL`
  - `ALLOWED_ORIGINS`
  - `ENABLE_API_DOCS`
  - `DATABASE_URL`
  - `ADMIN_API_KEY`
  - `FORWARDED_ALLOW_IPS`
  - `LOG_LEVEL`
- AI Video provider/config:
  - `AI_VIDEO_PROVIDER`
  - `AI_VIDEO_PROVIDER_API_KEY`
  - `AI_VIDEO_MODEL`
  - `AI_VIDEO_USE_FALLBACK`
  - `AI_VIDEO_USE_DEMO_FALLBACK`
  - `AI_VIDEO_DAILY_LIMIT`
  - `AI_VIDEO_REQUIRE_CREDIT`
  - `AI_VIDEO_DEFAULT_CREDIT`
  - `AI_VIDEO_COST_5S`
  - `AI_VIDEO_COST_8S`
  - `AI_VIDEO_COST_10S`
  - `AI_VIDEO_COST_1080P_MULTIPLIER`
  - `AI_VIDEO_WITH_AUDIO_EXTRA`
  - `AI_VIDEO_MAX_RETRY`
  - `AI_VIDEO_RETENTION_DAYS`
- AI Video storage:
  - `AI_VIDEO_STORAGE_PROVIDER`
  - `AI_VIDEO_STORAGE_BUCKET`
  - `AI_VIDEO_STORAGE_REGION`
  - `AI_VIDEO_STORAGE_ENDPOINT_URL`
  - `AI_VIDEO_STORAGE_ACCESS_KEY_ID`
  - `AI_VIDEO_STORAGE_SECRET_ACCESS_KEY`
  - `AI_VIDEO_STORAGE_PUBLIC_BASE_URL`
  - `AI_VIDEO_SIGNED_URL_EXPIRES_SECONDS`
  - `AI_VIDEO_WEBHOOK_SECRET`

### In `backend/app/*` (modular transition)
- `backend/app/core/config.py`: subset config values.
- `backend/app/services/health_service.py`: storage/provider readiness env checks.

## AI Video Error Code Audit

### Confirmed in current code
- `invalid_prompt`
- `provider_timeout`
- `quota_exceeded`
- `safety_rejected`
- `unsupported_parameter`
- `provider_network_error`
- `provider_unknown_error`
- `insufficient_credit`
- `daily_limit_exceeded`
- `provider_config_error` (existing in app.py; alias to `config_error` in new core map)
- `cancelled` (admin cancel flow)

### Target canonical map in core/errors
- Keep compatibility with existing codes.
- Add canonical keys:
  - `storage_error`
  - `config_error`
- Keep backward compatibility alias:
  - `provider_config_error` -> same user message as `config_error`.

## Notes
- Phase 6C only extracts config+error core; endpoint logic/shape stays unchanged.
- app.py remains source of truth for AI Video flow in this phase.
