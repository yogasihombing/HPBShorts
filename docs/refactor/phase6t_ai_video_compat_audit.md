# Phase 6T AI Video Compat Audit

## Functions audited in `backend/app/services/legacy/ai_video_compat.py`

- `legacy_generate(req, request)`
  - Caller: `legacy_ai_video_adapter.legacy_generate`
  - Flow: generate fallback compatibility path
  - Legacy reason: historical passthrough to `legacy_app.ai_video_generate`
  - Modular replacement: `AiVideoService.generate_video`
  - Status: MIGRATE_NOW

- `legacy_retry(job_id, request)`
  - Caller: `legacy_ai_video_adapter.legacy_retry`
  - Flow: retry compatibility path
  - Legacy reason: passthrough to `legacy_app.ai_video_retry`
  - Modular replacement: `AiVideoService.retry_job`
  - Status: MIGRATE_NOW

- `legacy_webhook(request)`
  - Caller: `legacy_ai_video_adapter.legacy_webhook`
  - Flow: webhook endpoint path
  - Legacy reason: passthrough to `legacy_app.ai_video_google_veo_webhook`
  - Modular replacement: `AiVideoService.handle_webhook`
  - Status: MIGRATE_NOW

- `legacy_admin_retry(job_id, request)`
  - Caller: `legacy_ai_video_adapter.legacy_admin_retry`
  - Flow: admin retry endpoint path
  - Legacy reason: passthrough to `legacy_app.admin_ai_video_retry`
  - Modular replacement: `AiVideoService.retry_admin_job`
  - Status: MIGRATE_NOW

## Result
- All passthroughs migrated to modular service delegation.
- No direct `legacy_app` import required in `ai_video_compat.py`.
