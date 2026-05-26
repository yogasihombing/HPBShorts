# Phase 6T Cleanup Report

## Migrated passthroughs
- generate -> `AiVideoService.generate_video`
- retry -> `AiVideoService.retry_job`
- webhook -> `AiVideoService.handle_webhook`
- admin retry -> `AiVideoService.retry_admin_job`

## Imports removed
- Removed `backend.app.legacy_app` dependency from `backend/app/services/legacy/ai_video_compat.py`.

## Current remaining legacy runtime dependency
- `backend/app/workers/legacy_worker_adapter.py` (allowed non-AI transitional flow).

## Scanner status target
- READY when only allowed legacy import remains.

## Validation
- Full compile/test/build/e2e/docker smoke + video URL checks executed.
