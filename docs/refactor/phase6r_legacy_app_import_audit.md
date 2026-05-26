# Phase 6R Legacy App Import Audit

## Summary
Goal Phase 6R: remove `backend.app.legacy_app` imports from modular runtime services. 

## Findings

### MIGRATE_NOW (completed in this phase)
- `backend/app/services/ai_video_service.py`
  - Purpose: config/constants, admin auth, error helper, provider/storage factory.
  - Replacement: `core.config`, `core.security`, `legacy_ai_video_adapter` thin helper, repository.
- `backend/app/services/ai_video_job_runner.py`
  - Purpose: provider selection, output dir helper, error mapping, db path.
  - Replacement: `core.config`, repository, modular provider/storage via adapter helper.
- `backend/app/services/credit_service.py`
  - Purpose: cost constants and db path.
  - Replacement: `core.config.get_settings()` + repository.
- `backend/app/api/deps.py`
  - Purpose: expose legacy app.
  - Replacement: modular admin dependency wrapper.
- `backend/app/core/security.py`
  - Purpose: admin auth from legacy helper.
  - Replacement: modular `ADMIN_API_KEY` checker.

### KEEP_TEMPORARILY
- `backend/app/services/legacy_ai_video_adapter.py`
  - Reason: compatibility shim still delegates some legacy behavior with lazy import.
  - Risk: transitional debt remains; not source-of-truth runtime route anymore.

### LEGACY_NON_AI_FLOW
- `backend/app/workers/legacy_worker_adapter.py`
  - Reason: non-AI worker flow still legacy-heavy.
  - Constraint: isolated file only, lazy import inside helper.

### TEST_ONLY_ALLOWLIST
- `tests/test_legacy_compatibility_wrappers.py`
- `tests/test_ai_video_legacy_compatibility.py`
- `tests/test_modular_endpoint_ownership.py`

## Risk Notes
- `legacy_ai_video_adapter.py` still imports `legacy_app` for compatibility behavior and needs next-phase reduction.
- No endpoint contract/path/method changes in this phase.
