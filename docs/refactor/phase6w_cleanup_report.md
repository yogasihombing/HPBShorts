# Phase 6W Cleanup Report

## Summary
- Internal worker default changed to `ai_video`.
- Legacy worker mode is now explicit and gated (`WORKER_MODE=legacy` + `LEGACY_WORKER_ENABLED=true`).
- Unknown worker mode now fails fast with clear message.
- Smoke script requester hardening added via `SMOKE_USER_ID` and `X-User-Id` headers.
- Cutover validator script and staging runbook added.

## Default/Policy
- Final default mode: `ai_video` when `WORKER_MODE` is unset.
- Legacy mode policy:
  - Allowed only when explicitly set and enabled.
  - `WORKER_MODE=legacy` + `LEGACY_WORKER_ENABLED=false` => fail closed.

## Compose/Env
- Env templates keep recommended defaults:
  - `WORKER_MODE=ai_video`
  - `LEGACY_WORKER_ENABLED=false`
- Compose files still have no dedicated worker service; worker execution remains ops-managed/manual unless infra adds service.

## Validation status
- check_app_py_thin_wrapper_readiness: READY
- check_legacy_export_usage: READY
- unit tests: pass
- frontend build/e2e: pass
- docker smoke: pass with `SMOKE_USER_ID`
- `/videos` access: 200 OK

## Next recommendation
- Phase 6X: production cutover execution + observation window + legacy mode usage confirmation from ops.
