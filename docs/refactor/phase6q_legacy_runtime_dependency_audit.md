# Phase 6Q Legacy Runtime Dependency Audit

## Findings

| File | Symbol/Import | Runtime/Test | Reason | Replacement | Status |
|---|---|---|---|---|---|
| `worker_runner.py` | `import app` (before 6Q) | runtime | thin-wrapper incompatibility risk + legacy coupling | modular worker boundary (`backend.app.workers.runner`) | MIGRATE_NOW |
| `backend/app/services/*` | `import backend.app.legacy_app` | runtime | transitional source for constants/helpers while boundary stabilizes | core config/errors + repo/service helpers | KEEP_TEMPORARILY |
| `backend/app/api/deps.py`, `core/security.py` | `import backend.app.legacy_app` | runtime | transitional admin auth reuse | move to core config/security modular-only | KEEP_TEMPORARILY |
| `tests/*` compatibility files | `import app` | test-only | intentional compatibility assertions | keep allowlist | TEST_ONLY_ALLOWLIST |
| `tests/*` contract/mutation/repo/credit | `import backend.app.legacy_app` | test-only | transitional constants/env paths | migrate to config/settings fixtures | KEEP_TEMPORARILY |
| `app.py` export `_run_ai_video_job` (before 6Q) | compatibility export | runtime compat | temporary backward compatibility | remove after scan proves no non-allowlist consumer | MIGRATE_NOW |

## Decision Summary
- Migrated now:
  - `worker_runner.py` AI Video path to modular boundary.
  - `_run_ai_video_job` export removed from `app.py` and compat exports.
- Kept temporarily:
  - service-level `backend.app.legacy_app` imports (documented transitional debt).
