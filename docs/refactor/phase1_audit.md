# Phase 1 Audit - Structure & Endpoint Parity

## Large Files and Coupling
- `app.py` (~6055 lines): monolith route + schema + service + provider + storage + sqlite + health + error mapping.
- `dashboard/src/App.jsx` (~2623 lines): view/tab orchestration + session/localStorage + polling + UI state.
- `dashboard/src/components/SaaShortsTab.jsx` (~1548 lines), `ResultCard.jsx` (~1090 lines), `SubtitleModal.jsx` (~1232 lines), `ThumbnailStudio.jsx` (~1150 lines).

## Backend Dependencies (high-level)
- `app.py` imports and coordinates: `editor.py`, `subtitles.py`, `hooks.py`, `translate.py`, `thumbnail.py`, `saasshorts.py`, `s3_uploader.py`.
- Runtime state and DB are shared globals in `app.py`.
- AI Video routes depend on env config, sqlite tables, provider fallback, storage abstraction, and status files.

## Endpoint Parity Checklist (from app.py)
Total endpoints detected: 58

### AI Video critical parity
- `POST /api/ai-video/generate`
- `GET /api/ai-video/status/{job_id}`
- `GET /api/ai-video/history`
- `GET /api/ai-video/usage`
- `POST /api/ai-video/jobs/{job_id}/retry`
- `POST /api/ai-video/webhook/google-veo`

### AI Video admin parity
- `GET /api/admin/ai-video/jobs`
- `GET /api/admin/ai-video/jobs/{job_id}`
- `POST /api/admin/ai-video/jobs/{job_id}/retry`
- `POST /api/admin/ai-video/jobs/{job_id}/cancel`
- `POST /api/admin/ai-video/cleanup`

### Health parity
- `GET /api/health/live`
- `GET /api/health/ready`
- `GET /api/health`

## Response-compatibility rules for refactor
- Keep JSON keys and status codes identical on AI Video + health + admin AI Video endpoints.
- Keep fallback behavior (`AI_VIDEO_USE_FALLBACK`) unchanged.
- Keep retry/credit/error code behavior unchanged.

## Main Risks Before Refactor
1. `tests/test_ai_video.py` imports module `app` directly and accesses internals (`_db_*`, globals), so deep moves can break tests even if API still works.
2. AI Video endpoint behavior depends on shared global state in `app.py`; partial moves can cause state divergence.
3. Docker/uvicorn entrypoint compatibility must be preserved while introducing `backend/app/main.py`.
4. Frontend AI Video split must preserve import paths to avoid breaking `App.jsx` and existing screens.

## Safe Strategy
- Phase 2: create modular skeleton and adapter layers first.
- Keep `app.py` as source of truth during initial migration.
- Move call-sites gradually via wrappers/re-exports.
- Run compile + unittest + frontend build/e2e after each phase.
