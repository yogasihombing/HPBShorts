# Phase 6S Legacy AI Video Adapter Audit

## Concern Mapping

1. Identity/requester
- `get_requester_identity`, `legacy_get_requester_identity`
- Caller: `ai_video_service`
- Status: MIGRATE_NOW -> moved to `backend.app.core.identity`.

2. Prompt/validation
- `sanitize_prompt`, `build_enhanced_video_prompt`, moderate prompt checks
- Caller: `ai_video_service`
- Status: MIGRATE_NOW -> moved to `backend.app.services.ai_video_prompt_service` (+ local moderation helper).

3. Error formatting
- `ai_error_response`, `map_ai_video_error_to_user_message`
- Caller: service/runner
- Status: MIGRATE_NOW -> uses `core.errors`.

4. Admin/auth
- `require_admin_request`, admin list/detail wrappers
- Caller: admin service path
- Status: MIGRATE_NOW -> uses `core.security` + repository.

5. Retry/webhook
- `legacy_retry`, `legacy_admin_retry`, `legacy_webhook`, `legacy_generate`
- Caller: compatibility fallback paths
- Status: KEEP_TEMPORARY -> isolated in `backend.app.services.legacy.ai_video_compat`.

6. Compatibility passthrough
- legacy-only wrappers that used to call legacy_app directly
- Status: split; adapter now modular facade, passthrough isolated.

## Recommendation
- Next phase should replace `services/legacy/ai_video_compat.py` wrappers with modular implementations, then remove `legacy_app` dependency from AI-video compatibility layer entirely.
