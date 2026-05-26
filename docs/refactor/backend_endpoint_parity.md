# Backend Endpoint Parity Baseline (Phase 6A)

Scope migrasi bertahap (tanpa ubah kontrak): Health + AI Video + Admin AI Video.

## 1) GET `/api/health`
- Method: `GET`
- Path: `/api/health`
- Request body: none
- Query params: none
- Success response: object setara `ready` (`status`, `appEnv`, `database`, `storage`, `providerConfigured`, `timestamp`)
- Error response: object readiness dengan `status=error` atau HTTP error jika runtime crash
- Auth/admin: none
- Fallback behavior: provider fallback dianggap `configured` saat `AI_VIDEO_USE_FALLBACK=true`

## 2) GET `/api/health/live`
- Method: `GET`
- Path: `/api/health/live`
- Request body: none
- Query params: none
- Success response: `{"status":"ok","timestamp":"..."}`
- Error response: HTTP 5xx only when runtime failure
- Auth/admin: none
- Fallback behavior: not applicable

## 3) GET `/api/health/ready`
- Method: `GET`
- Path: `/api/health/ready`
- Request body: none
- Query params: none
- Success response: `status`, `appEnv`, `database`, `storage`, `providerConfigured`, `timestamp`
- Error response: `status=error` if dependency not ready
- Auth/admin: none
- Fallback behavior: `providerConfigured=true` when fallback enabled even without provider key

## 4) POST `/api/ai-video/generate`
- Method: `POST`
- Path: `/api/ai-video/generate`
- Request body: `{prompt, style, aspectRatio, duration, resolution, withAudio}`
- Query params: none
- Success response: `{"jobId":"...","status":"queued"}`
- Error response: compatibility `_ai_error_response` with `errorCode`, `message`, optional `details`, header `X-Error-Code`
- Auth/admin: requester identity from header `X-User-Id` or IP+UA hash
- Fallback behavior: if provider key missing but fallback enabled, tetap queued+processed fallback

## 5) GET `/api/ai-video/status/{job_id}`
- Method: `GET`
- Path: `/api/ai-video/status/{job_id}`
- Request body: none
- Query params: none
- Success response: formatted AI video job status/result
- Error response: 404 not found/unauthorized requester
- Auth/admin: requester-scoped
- Fallback behavior: completed via fallback output when fallback job

## 6) GET `/api/ai-video/history`
- Method: `GET`
- Path: `/api/ai-video/history`
- Request body: none
- Query params: `limit` (default 20)
- Success response: `{"jobs":[...]}`
- Error response: compatibility error if runtime failure
- Auth/admin: requester-scoped
- Fallback behavior: history includes fallback-generated jobs

## 7) GET `/api/ai-video/usage`
- Method: `GET`
- Path: `/api/ai-video/usage`
- Request body: none
- Query params: none
- Success response: `{dailyLimit, usedToday, remainingToday, creditBalance, requireCredit}`
- Error response: compatibility error if runtime failure
- Auth/admin: requester-scoped
- Fallback behavior: unaffected

## 8) POST `/api/ai-video/jobs/{job_id}/retry`
- Method: `POST`
- Path: `/api/ai-video/jobs/{job_id}/retry`
- Request body: none
- Query params: none
- Success response: sama seperti generate (`jobId`, `status`)
- Error response: `invalid_state`, `retry_not_allowed`, `retry_limit_exceeded`, `not_found`
- Auth/admin: requester-scoped
- Fallback behavior: retry tetap mengikuti config fallback/provider aktif

## 9) POST `/api/ai-video/webhook/google-veo`
- Method: `POST`
- Path: `/api/ai-video/webhook/google-veo`
- Request body: provider webhook payload JSON
- Query params: none
- Success response: `{"ok":true,"received":true,"event":...}`
- Error response: 403 invalid webhook secret
- Auth/admin: secret header `X-AI-Video-Webhook-Secret`
- Fallback behavior: not applicable

## 10) GET `/api/admin/ai-video/jobs`
- Method: `GET`
- Path: `/api/admin/ai-video/jobs`
- Request body: none
- Query params: `status`, `limit`, `offset`, `date_from`, `date_to`
- Success response: `{jobs, total, summary}`
- Error response: 401/403/503 admin key issue
- Auth/admin: `X-Admin-Api-Key` required
- Fallback behavior: includes fallback jobs when exist

## 11) GET `/api/admin/ai-video/jobs/{job_id}`
- Method: `GET`
- Path: `/api/admin/ai-video/jobs/{job_id}`
- Request body: none
- Query params: none
- Success response: formatted single job
- Error response: 404 if not found, 401/403/503 admin auth
- Auth/admin: required
- Fallback behavior: same shape

## 12) POST `/api/admin/ai-video/jobs/{job_id}/retry`
- Method: `POST`
- Path: `/api/admin/ai-video/jobs/{job_id}/retry`
- Request body: none
- Query params: none
- Success response: same as retry user endpoint
- Error response: 404/400 + admin auth errors
- Auth/admin: required
- Fallback behavior: same as retry

## 13) POST `/api/admin/ai-video/jobs/{job_id}/cancel`
- Method: `POST`
- Path: `/api/admin/ai-video/jobs/{job_id}/cancel`
- Request body: none
- Query params: none
- Success response: `{"jobId":"...","status":"failed|completed|..."}`
- Error response: 404 + admin auth errors
- Auth/admin: required
- Fallback behavior: unaffected

## 14) POST `/api/admin/ai-video/cleanup`
- Method: `POST`
- Path: `/api/admin/ai-video/cleanup`
- Request body: none
- Query params: none
- Success response: cleanup summary (`scanned`, `removed`)
- Error response: admin auth errors
- Auth/admin: required
- Fallback behavior: cleanup respects active jobs guard

## Migration Status Update (after Phase 6C)
- Health: migrated to modular router/service (`backend/app/api/routes/health.py`, `backend/app/services/health_service.py`).
- Config core: extracted (`backend/app/core/config.py`).
- Errors core: extracted (`backend/app/core/errors.py`).
- AI Video: still legacy adapter (router -> service adapter -> `app.py` logic).
- Admin AI Video: still legacy adapter (router -> legacy functions).

## Next Recommended Phase
- 6D: Schema Migration (`backend/app/schemas/ai_video.py`) with strict response-field parity checks.

## Migration Status Update (after Phase 6D)
- Health: migrated to modular router/service.
- Config core: extracted.
- Errors core: extracted.
- AI Video schemas: extracted to `backend/app/schemas/ai_video.py`.
- AI Video business logic: still legacy adapter (`backend/app/services/ai_video_service.py` -> `app.py`).
- AI Video DB/provider/storage: still legacy `app.py`.
- Admin AI Video: schema prepared in modular layer, logic still legacy adapter.

## Next Recommended Phase
- Phase 6E: Storage Layer Migration (small boundary, low blast radius), then 6F Provider Layer Migration.

## Migration Status Update (after Phase 6E)
- Health: migrated to modular router/service.
- Config core: extracted.
- Errors core: extracted.
- AI Video schemas: extracted.
- Storage layer: extracted to `backend/app/storage` (`base/local/s3/factory`).
- AI Video business logic: still legacy adapter in `app.py`.
- AI Video provider/DB/service logic: still legacy `app.py`.
- Admin AI Video: logic still legacy adapter.

## Next Recommended Phase
- Phase 6F: Provider Layer Migration.

## Migration Status Update (after Phase 6F)
- Health: migrated to modular router/service.
- Config core: extracted.
- Errors core: extracted.
- AI Video schemas: extracted.
- Storage layer: extracted.
- Provider layer: extracted to `backend/app/providers/ai_video` (`base/fallback/google_veo/factory`).
- AI Video business logic: still legacy adapter in `app.py`.
- DB/repository/service: still legacy `app.py`.

## Next Recommended Phase
- Phase 6H: AI Video Service Boundary Migration (recommended sebelum 6G karena run loop masih sangat terikat ke update status/audit/credit di `app.py`).

## Migration Status Update (after Phase 6H)
- Health: migrated to modular router/service.
- Config core: extracted.
- Errors core: extracted.
- AI Video schemas: extracted.
- Storage layer: extracted.
- Provider layer: extracted.
- AI Video service boundary: introduced in `backend/app/services/ai_video_service.py`, delegating to legacy adapter (`backend/app/services/legacy_ai_video_adapter.py`) where needed.
- DB/repository: still legacy `app.py`.
- Legacy white-box tests: still active.

## Next Recommended Phase
- Phase 6G: DB Repository Migration (extract query/transaction layer), then Phase 6I to move `run_job` orchestration from `app.py` to service.

## Migration Status Update (after Phase 6G)
- Health: migrated to modular router/service.
- Config core: extracted.
- Errors core: extracted.
- AI Video schemas: extracted.
- Storage layer: extracted.
- Provider layer: extracted.
- AI Video service boundary: introduced.
- DB repository: extracted to `backend/app/db/session.py` and `backend/app/db/ai_video_repo.py`.
- DB migration scope in use: read-only endpoints (`status`, `history`, `usage`, `admin jobs`, `admin job detail`) via service/legacy adapter now use repository access.
- Run job orchestration: still legacy `app.py`.
- Credit/refund orchestration in generate/run/retry write path: still legacy `app.py` (unchanged semantics).

## Next Recommended Phase
- Phase 6I: Run Job Orchestration Migration.

## Migration Status Update (after Phase 6I)
- Health: migrated to modular router/service.
- Config core: extracted.
- Errors core: extracted.
- AI Video schemas: extracted.
- Storage layer: extracted.
- Provider layer: extracted.
- AI Video service boundary: introduced.
- DB repository: extracted (read-only path active + partial write helpers used by runner).
- Run job orchestration: migrated to modular runner `backend/app/services/ai_video_job_runner.py` with compatibility wrapper in `app.py`.
- Remaining legacy write orchestration: generate/retry/admin cancel-cleanup route logic still legacy `app.py`.
- Credit/refund semantics: kept compatible (runner still follows legacy refund condition).

## Next Recommended Phase
- Phase 6J/next: migrate generate+retry mutation orchestration fully into service layer, then prune legacy helpers.

## Migration Status Update (after Phase 6J)
- Health: migrated.
- Config: extracted.
- Errors: extracted.
- Schema: extracted.
- Storage: extracted.
- Provider: extracted.
- Service boundary: introduced.
- DB repository: read-only + runner write-path migrated.
- Run job orchestration: migrated.
- Mutation routes:
  - `generate`: migrated to service orchestration (`AiVideoService.generate_video`) with compatibility helpers.
  - `retry`: migrated to service orchestration (`AiVideoService.retry_job`) with compatibility helpers.
  - `admin cancel`: delegated via service -> legacy adapter (behavior unchanged).
  - `admin cleanup`: delegated via service -> legacy adapter (behavior unchanged).
- Remaining legacy:
  - admin cancel/cleanup internal implementation in `app.py`
  - legacy credit/refund helper path
  - legacy route functions kept for compatibility.

## Next Recommended Phase
- Phase 6K: switch mutation write-path admin cancel/cleanup to repository/service internals and reduce legacy helper duplication.

## Migration Status Update (after Phase 6K)
- Health: migrated.
- Config: extracted.
- Errors: extracted.
- Schema: extracted.
- Storage: extracted.
- Provider: extracted.
- Service boundary: introduced.
- DB repository: read/write mostly migrated.
- Run job orchestration: migrated.
- Mutation generate/retry: migrated.
- Admin cancel/cleanup: migrated to service-level orchestration with repository + filesystem guard behavior.
- Credit/refund: consolidated via `backend/app/services/credit_service.py` (runner refund + generate deduct now use credit service semantics).
- Remaining legacy:
  - legacy route functions in `app.py` kept as compatibility fallback,
  - selected legacy helpers still present (not removed yet).

## Next Recommended Phase
- Phase cleanup: remove unused legacy wrappers/helpers after proving no call-sites remain.

## Migration Status Update (after Phase 6K)
- Health: migrated.
- Config: extracted.
- Errors: extracted.
- Schema: extracted.
- Storage: extracted.
- Provider: extracted.
- Service boundary: introduced.
- DB repository: read/write mostly migrated.
- Run job orchestration: migrated.
- Mutation generate/retry: migrated.
- Admin cancel/cleanup: migrated via service+repository orchestration.
- Credit/refund: centralized to `AiVideoCreditService` with legacy-compatible semantics.
- Remaining legacy: compatibility helpers and duplicate legacy routes in `app.py`.

## Migration Status Update (after Phase 6L)
- Health: modular source-of-truth.
- Config: modular source-of-truth.
- Errors: modular source-of-truth.
- Schema: modular source-of-truth.
- Storage: modular source-of-truth.
- Provider: modular source-of-truth.
- Service boundary: modular source-of-truth.
- DB repository: mostly modular source-of-truth.
- Run job orchestration: modular source-of-truth.
- Generate/retry mutation: modular source-of-truth.
- Credit/refund: modular source-of-truth.
- Admin cancel/cleanup: modular source-of-truth.
- Legacy `app.py`: compatibility fallback/wrapper.
- Route duplication: terdeteksi (modular + legacy) dan terdokumentasi; precedence saat ini modular.

### Remaining blockers before thin-wrapper switch
- White-box tests masih bergantung internal `app.py`.
- Duplicate legacy helpers/routes masih ada untuk compatibility.
- Beberapa helper side-effect lama masih dipakai fallback path.

## Next Recommended Phase
- Phase 6M: White-Box Test Migration + Thin Wrapper Switch Preparation.

## Migration Status Update (after Phase 6M)
- White-box test migration: **in progress / mostly migrated**.
  - Migrated: `test_ai_video_contract.py`, `test_ai_video_repo_contract.py`, sebagian `test_ai_video_job_runner.py`, `test_ai_video_mutation_service.py`, `test_admin_mutation_service.py`, `test_credit_service.py`.
  - Compatibility-heavy retained: `test_ai_video.py`, `test_legacy_compatibility_wrappers.py`.
- app.py thin wrapper readiness: **NOT_READY**.
- Remaining app.py test import dependencies: DB helper/credit helper, legacy provider-storage aliases, `_run_ai_video_job`, `ai_video_jobs`.
- Duplicate legacy routes: masih present, precedence aman (modular menang).

## Next Recommended Phase
- Phase 6N: finalize test migration from `test_ai_video.py` + remove critical legacy test imports + prepare actual thin-wrapper switch.

## Migration Status Update (after Phase 6N)
- `tests/test_ai_video.py`: migrated/split; no longer source of white-box internals.
- Thin wrapper readiness checker: updated with allowlist and modular replacement suggestions.
- Allowed compatibility imports: `test_legacy_compatibility_wrappers.py`, `test_modular_endpoint_ownership.py`, `test_ai_video_legacy_compatibility.py`.
- Duplicate legacy routes: still present, modular remains source-of-truth by mount order.

## Migration Status Update (after Phase 6O)
- `app.py`: thin wrapper.
- Duplicate legacy routes: removed from runtime (legacy mount disabled in modular app).
- Modular routes: source-of-truth.
- `/videos` serving: modular (`StaticFiles` mount in `backend/app/main.py`).
- Remaining legacy code: archived in `backend/app/legacy_app.py` and compatibility exports only.

## Migration Status Update (after Phase 6P)
- `app.py` thin wrapper: stable.
- Compatibility exports remaining: `_run_ai_video_job` only.
- Legacy app archive: `backend/app/legacy_app.py` (not mounted in runtime).
- Duplicate legacy routes: removed from runtime.
- Non-AI-video legacy flows: archived only, not runtime source-of-truth.
- Next cleanup blockers:
  - `legacy_app` imports still used by several tests/services for transitional constants.
  - `_run_ai_video_job` compatibility export pending removal decision.

## Migration Status Update (after Phase 6Q)
- `app.py` exports: `app` only.
- `worker_runner.py`: migrated to modular worker boundary dispatcher.
- `legacy_app` import status: still present in transitional services/adapters/tests (documented debt).
- runtime endpoint ownership unchanged: modular routes remain source-of-truth.

## Phase 6R Update
- `app.py` export tetap `app` only.
- Modular runtime service (`ai_video_service`, `ai_video_job_runner`, `credit_service`) sudah tidak direct import `backend.app.legacy_app`.
- `worker_runner.py` tetap wrapper modular.
- `legacy_worker_adapter.py` masih isolated transitional dependency untuk non-AI worker flow.
- Endpoint critical ownership tetap modular source-of-truth.

## Phase 6S Update
- `legacy_ai_video_adapter.py` split by concern and converted into modular facade.
- New source-of-truth helpers:
  - identity: `backend.app.core.identity`
  - prompt: `backend.app.services.ai_video_prompt_service`
  - errors: `backend.app.core.errors`
  - admin auth: `backend.app.core.security`
- Transitional legacy passthrough isolated to `backend/app/services/legacy/ai_video_compat.py`.

## Phase 6T Update
- `backend/app/services/legacy/ai_video_compat.py` no longer imports `legacy_app`.
- Generate/retry/webhook/admin-retry passthroughs now delegate to modular `AiVideoService`.
- Remaining runtime legacy dependency for app code is isolated to `backend/app/workers/legacy_worker_adapter.py` (non-AI flow).
- `app.py` remains thin wrapper exporting `app` only.

## Phase 6U Update
- `legacy_app` runtime dependency status:
  - AI Video runtime/service: removed
  - modular services (`services/api/db/core`): clean
  - `worker_runner.py`: modular wrapper
  - `backend/app/workers/legacy_worker_adapter.py`: isolated non-AI technical debt (accepted for now)
- `app.py` export remains `app` only.
- scanner remains READY under tightened policy.

## Phase 6W Update
- Worker default mode: `ai_video` when `WORKER_MODE` is unset.
- Legacy worker mode: explicit only (`WORKER_MODE=legacy` + `LEGACY_WORKER_ENABLED=true`).
- Legacy worker remains isolated fallback (`backend/app/workers/legacy_worker_adapter.py`).
- Smoke requester hardening implemented (`SMOKE_USER_ID` + `X-User-Id` headers in smoke script).
- Scanner status remains READY.

## Phase 6X Update
- Worker cutover evidence phase: prepared with executable evidence collector script (`scripts/collect_worker_cutover_evidence.sh`).
- app.py status: thin wrapper (`app` only).
- Worker mode: `ai_video` default internal.
- Legacy mode: explicit rollback only (`WORKER_MODE=legacy` + `LEGACY_WORKER_ENABLED=true`).
- Observation status: pending operational run (24–72h) using `docs/refactor/phase6x_observation_window_template.md`.

## Phase 6Y Update
- Worker cutover evidence: local READY, staging/production evidence pending.
- Observation review phase: scripts/templates added for 24–72h decision gate.
- Legacy deprecation decision: pending real environment evidence/sign-off.
- app.py export remains `app` only.
- Scanner status remains READY.

## Phase 6Z Update
- Staging evidence status: **PENDING** (not yet submitted).
- Production evidence status: **PENDING** (not yet submitted).
- Observation decision: **EXTEND_OBSERVATION** (local-only evidence is insufficient for final deprecation).
- Legacy worker decision: keep legacy adapter as operational fallback gate until real environment sign-off.
- `app.py` status: thin wrapper (`app` only).
- Scanner status: READY.

## Phase 6AA Update
- Staging evidence status: **PENDING** (no staging report found).
- Production evidence status: **PENDING** (no production report found).
- Observation decision: **EXTEND_OBSERVATION**.
- Legacy worker status: **observation extended** (not deprecated yet).
- `app.py` status: thin wrapper (`app` only).
- Scanner status: READY.

## Phase 6-FREEZE Baseline
- Local modular baseline: **STABLE**.
- `app.py`: thin wrapper / app only.
- AI Video route/service/provider/storage/db/runner: modular source-of-truth.
- Worker mode default: `ai_video`.
- `legacy_worker_adapter.py`: kept as isolated non-AI legacy dependency.
- `legacy_app.py`: archive/rollback reference.
- Phase 6AA decision: **EXTEND_OBSERVATION** (pending staging/production evidence).
