# Phase 6Q Worker Runner Audit

## Purpose
`worker_runner.py` digunakan sebagai CLI worker eksternal (queue processing) untuk flow legacy non-AI-video, dan kini juga perlu mendukung AI Video modular mode tanpa dependency ke `app.py`.

## Previous State (before 6Q)
- `worker_runner.py` meng-import `app` dan mengakses banyak helper legacy secara langsung.
- Berisiko rusak setelah `app.py` menjadi thin wrapper.

## 6Q Migration Decision
- `worker_runner.py` dijadikan thin wrapper ke `backend.app.workers.runner`.
- Mode worker:
  - `WORKER_MODE=ai_video`: gunakan `AiVideoJobRunner` via `backend.app.workers.ai_video_worker`.
  - default `legacy`: delegasi ke `backend.app.workers.legacy_worker_adapter` (arsip non-AI flow).

## Ops/Runtime Impact
- CLI entrypoint `python worker_runner.py` tetap ada.
- AI Video flow tidak lagi import `app.py`/`legacy_app.py`.
- Legacy non-AI flow tetap tersedia sebagai fallback terpisah.

## Recommendation
- next: migrasi non-AI legacy worker logic dari `legacy_worker_adapter` ke boundary modular bertahap.
