# Phase 6O Pre-Switch Readiness

## Readiness Command
- Command: `python3 scripts/check_app_py_thin_wrapper_readiness.py`
- Result: `READY`

## Intentional `app.py` imports (allowlist)
- `tests/test_legacy_compatibility_wrappers.py`
- `tests/test_modular_endpoint_ownership.py`
- `tests/test_ai_video_legacy_compatibility.py`

## Compatibility symbols allowed from `app.py`
- `app`
- `_run_ai_video_job`
- `GoogleVeoVideoProvider`
- `LocalStorageProvider`
- `S3CompatibleStorageProvider`
- `_ai_error_response`
- `_map_ai_video_error_to_user_message`

## Endpoint Critical Status (pre-switch)
Semua endpoint critical sudah dimiliki modular route:
- Health: `/api/health`, `/api/health/live`, `/api/health/ready`
- AI Video: generate/status/history/usage/retry/webhook
- Admin AI Video: jobs/detail/retry/cancel/cleanup

## Duplicate Route Status (pre-switch)
- Duplicate route modular + legacy masih ada sebelum switch karena `app.mount("/", legacy.app)`.
- Winner runtime: modular route (router include dulu, mount legacy belakangan).
