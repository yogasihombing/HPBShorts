# Candidate Cleanup (Not Removed Yet)

## 1) Safe cleanup after test migration
- Legacy wrapper-only helper di `app.py` yang sudah hanya delegasi ke modular layer.
Reason: tidak lagi source-of-truth, tetapi masih dipakai white-box test.
Dependent tests: `tests/test_ai_video.py`, `tests/test_ai_video_job_runner.py`.
Suggested phase: 6M/6N.
Validation needed: full unittest + docker smoke.

- Duplicate error/provider mapping lama:
  - `_categorize_provider_error`
  - `_map_ai_video_error_to_user_message`
Reason: sudah ada mapping modular, namun path legacy masih referensi.
Dependent tests: contract + white-box legacy.
Suggested phase: 6N.
Validation needed: error shape parity tests.

- Legacy admin wrapper di adapter (`legacy_admin_cancel`, `legacy_admin_cleanup`) jika call-site runtime sudah nol.
Reason: adapter deprecated.
Dependent tests: `tests/test_admin_mutation_service.py`.
Suggested phase: 6N.
Validation needed: admin mutation contract tests.

## 2) Needs manual review
- Root python utilities: `main.py`, `saasshorts.py`, `editor.py`, `hooks.py`, `s3_uploader.py`, `worker_runner.py`, `subtitles.py`, `thumbnail.py`, `translate.py`.
Reason: belum dipastikan seluruh call-site runtime/deploy.
Dependent tests: tidak langsung.
Suggested phase: cleanup root terpisah.
Validation needed: grep call-site + smoke.

- Runtime folders lama: `output/`, `uploads/`.
Reason: masih path aktif Docker/smoke.
Dependent tests: smoke AI video.
Suggested phase: setelah path switch tervalidasi.
Validation needed: docker smoke + video URL parity.

- Legacy DB helper lama di `app.py`.
Reason: masih dipakai white-box tests.
Dependent tests: `tests/test_ai_video.py`, `tests/test_ai_video_repo_contract.py`.
Suggested phase: setelah migrasi test.
Validation needed: repo + contract tests.

## 3) Do not remove yet
- `app.py` object `app` (uvicorn/Docker compatibility).
Reason: entrypoint compatibility.
Dependent tests: all API tests and Docker smoke.
Suggested phase: terakhir setelah thin-wrapper switch final.
Validation needed: docker compose + curl health.

- Fallback safety path (`AI_VIDEO_USE_FALLBACK` flow + demo video path).
Reason: critical production fallback requirement.
Dependent tests: smoke + provider fallback tests.
Suggested phase: jangan dihapus.
Validation needed: smoke fallback completed.

- Legacy helpers yang masih dipakai white-box tests.
Reason: memutus test existing.
Dependent tests: `tests/test_ai_video.py` dan turunan.
Suggested phase: setelah Phase 6M selesai.
Validation needed: migrate tests first.

## Additional Large Assets (manual)
- Demo/binary/model di root: `demo-openshorts.mp4`, `churchil_queen_vertical.gif`, `churchil_queen_vertical_short.gif`, `yolov8n.pt`.
Reason: perlu review lokasi final (`assets/demo`/`models`) dan reference path.

## Phase 6M Migration Notes
- Tests migrated away from direct internal helpers:
  - `tests/test_ai_video_contract.py`
  - `tests/test_ai_video_repo_contract.py`
  - `tests/test_ai_video_job_runner.py` (partial)
  - `tests/test_ai_video_mutation_service.py` (partial)
  - `tests/test_admin_mutation_service.py` (partial)
  - `tests/test_credit_service.py` (partial)

- `app.py` symbols still required by tests (blocker thin-wrapper):
  - `_init_ai_video_db`, `_db_execute`, `_db_fetchone`, `_db_now_iso`, `_db_get_ai_video_job`, `_write_ai_video_status`
  - `_get_credit_balance`, `_adjust_credit`
  - `_run_ai_video_job`, `_get_ai_video_storage_provider`
  - `ai_video_jobs`
  - `GoogleVeoVideoProvider`, `LocalStorageProvider`, `S3CompatibleStorageProvider`

- Safe to remove after Phase 6N (if readiness script green):
  - duplicate legacy route helpers AI Video/Admin
  - compatibility alias provider/storage lama
  - duplicate DB/credit test-only helper wrappers

- Route duplicate removal candidates:
  - `app.py` route handlers for `/api/health*`, `/api/ai-video/*`, `/api/admin/ai-video/*` after final ownership lock.

## Phase 6N Notes
- `app.py` symbols no longer used by migrated split tests from old `tests/test_ai_video.py`.
- Candidate symbols safe for wrapper removal in Phase 6O (after readiness + compatibility lock):
  - `_db_fetchone`, `_db_execute`, `_db_now_iso`, `_get_credit_balance`, `_adjust_credit` (test-only dependency removed from migrated AI-video aggregate path).
- Symbols still required by compatibility allowlist:
  - `_run_ai_video_job`
  - `GoogleVeoVideoProvider`, `LocalStorageProvider`, `S3CompatibleStorageProvider`
  - `_ai_error_response`, `_map_ai_video_error_to_user_message`

## Phase 6O Updates
- Legacy AI Video/Admin route handlers di `backend/app/legacy_app.py` sekarang status: archived / cleanup candidate (runtime utama tidak lagi mount legacy root app).
- Legacy DB/credit/provider/storage helper di `backend/app/legacy_app.py`: archived / cleanup candidate.
- Compatibility exports (`backend/app/compat/legacy_exports.py`): keep sementara sampai Phase 6P untuk final external-compat decision.

## Phase 6P Compatibility Cleanup Buckets

### 1) Removed in Phase 6P
- app compatibility exports removed:
  - `GoogleVeoVideoProvider`
  - `LocalStorageProvider`
  - `S3CompatibleStorageProvider`
  - `_ai_error_response`
  - `_map_ai_video_error_to_user_message`

### 2) Still exported for compatibility
- `_run_ai_video_job`

### 3) Keep until Phase 6Q
- `_run_ai_video_job` export (evaluate external dependency before removal).

### 4) Legacy archive deletion candidates
- `backend/app/legacy_app.py` internals (route handlers, DB helpers, provider/storage aliases) setelah seluruh compatibility dependency hilang.

### 5) Manual review required
- `worker_runner.py` still legacy-driven import flow.
- Non-AI-video legacy constants usage in tests/services via `backend.app.legacy_app`.

## Phase 6Q Updates
- `_run_ai_video_job` compatibility export: removed.
- `worker_runner.py` status: modular wrapper dispatcher; legacy flow moved to `backend/app/workers/legacy_worker_adapter.py`.
- Legacy app deletion blockers:
  - service-level transitional imports from `backend.app.legacy_app`
  - non-AI legacy worker adapter still active as fallback
  - test-level transitional constants sourced from `legacy_app`

## Phase 6R
- Removed from modular runtime imports:
  - direct `backend.app.legacy_app` imports in core service modules.
- Remaining cleanup blockers:
  - `backend/app/services/legacy_ai_video_adapter.py` transitional imports.
  - `backend/app/workers/legacy_worker_adapter.py` non-AI legacy flow.

## Phase 6S
- `backend/app/services/legacy_ai_video_adapter.py`: no direct `legacy_app` import (done).
- Remaining transitional wrapper: `backend/app/services/legacy/ai_video_compat.py`.
- Deletion blocker for `legacy_app.py`: retry/webhook/admin-retry compatibility path still routed via transitional module.

## Phase 6T
- `services/legacy/ai_video_compat.py` migrated to modular delegation (no legacy import).
- Candidate cleanup next phase:
  - remove/deprecate compat shim if no external import path requires it.
  - keep `legacy_worker_adapter.py` until non-AI worker flow is modularized.

## Phase 6U
- `backend/app/workers/legacy_worker_adapter.py`
  - status: KEEP_ISOLATED (non-AI flow)
  - remove only when ops confirms mode legacy unused.
- `legacy_app.py` deletion blockers:
  1. legacy worker mode deprecated or migrated
  2. no runtime import `legacy_app`
  3. rollback window expired
  4. ops confirmation complete

## Phase 6W
- `legacy_worker_adapter.py` cleanup remains blocked until staging/prod cutover observation completes.
- `legacy_app.py` deletion remains blocked until legacy mode is confirmed unused by ops.
- Default legacy fallback in worker runner replaced by explicit worker mode policy.

## Phase 6X
- `legacy_worker_adapter.py` cleanup remains blocked until staging/production observation window is completed and stable.
- `legacy_app.py` archive deletion remains blocked until no operational legacy worker usage is observed.
- Cleanup candidates after 24–72h stable observation:
  - `backend/app/workers/legacy_worker_adapter.py`
  - `backend/app/legacy_app.py` archive
  - legacy worker operation docs/path references

## Phase 6Y
- `legacy_worker_adapter.py` is not removable until Phase 6Y decision reaches `DEPRECATE_LEGACY_WORKER` or `READY_FOR_LEGACY_CLEANUP`.
- `legacy_app.py` archive is not removable until legacy worker cleanup completes.
- Current deletion blockers:
  - no staging/production evidence report submitted yet
  - no 24–72h observation sign-off yet

## Phase 6Z
- `legacy_worker_adapter.py` status: **keep** (deprecation decision not finalized; awaiting staging/production evidence + observation sign-off).
- `legacy_app.py` status: **archive/rollback reference** (not removable yet).
- Cleanup not allowed until:
  1. staging and production evidence reports are submitted,
  2. 24-72h observation is completed,
  3. PIC/ops sign-off confirms no legacy worker usage.

## Phase 6AA
- `legacy_worker_adapter.py` current status: **keep (observation extended)**.
- `legacy_app.py` current status: **archive + rollback reference**.
- Cleanup blockers:
  - no staging evidence report
  - no production evidence report
  - no 24–72h real environment sign-off
- Sign-off status: **pending ops/PIC**.

## Phase 6-FREEZE
- `legacy_worker_adapter.py` cleanup: **ditunda**.
- `legacy_app.py` cleanup: **ditunda**.
- Syarat cleanup final:
  1. staging evidence READY
  2. production evidence READY
  3. observation 24–72 jam selesai
  4. OPS/PIC sign-off
  5. no legacy usage
  6. no rollback used
- Sampai syarat terpenuhi, **jangan hapus file legacy**.
