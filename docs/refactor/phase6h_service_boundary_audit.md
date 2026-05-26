# Phase 6H Service Boundary Audit

## Scope
Membentuk service boundary modular AI Video (`backend/app/services`) dengan pendekatan compatibility-first.

## Generate Flow
- Legacy function: `ai_video_generate`
- Lokasi: `app.py`
- Input/output: `AiVideoGenerateRequest`, `Request` -> `dict | JSONResponse`
- Endpoint: `POST /api/ai-video/generate`
- Dependencies: prompt sanitize/validate, moderation, usage DB, credit, provider factory, run loop dispatch
- Aman dipindah sekarang: boundary orchestration saja
- Tetap legacy adapter: logika DB+credit+run loop detail
- Risiko: tinggi bila ubah urutan credit/refund

## Prompt Helpers
- Legacy functions: `_sanitize_prompt`, `build_enhanced_video_prompt`
- Lokasi: `app.py`
- Input/output: string/dict helpers
- Dependencies: pure string/format logic
- Aman dipindah: ya (secara teori)
- Keputusan fase ini: tetap legacy via adapter agar test white-box tetap stabil

## Limits/Credit
- Legacy functions: `_upsert_usage_row`, `_get_credit_balance`, `_adjust_credit`, `_estimate_credit_cost`
- Lokasi: `app.py`
- Dependencies: SQLite tables + constants/env
- Aman dipindah: belum (menunggu 6G)
- Tetap legacy adapter: ya

## Job Orchestration
- Legacy functions: `_run_ai_video_job`, `_write_ai_video_status`, `_db_get_ai_video_job`, `_audit_ai_video`
- Lokasi: `app.py`
- Dependencies: provider, storage, DB, refund, status persistence
- Aman dipindah: belum (coupling tinggi)
- Tetap legacy adapter: ya

## Status/History/Usage
- Legacy functions: `ai_video_status`, `ai_video_history`, `ai_video_usage`, `_format_ai_video_response`
- Lokasi: `app.py`
- Dependencies: DB read + storage signed URL
- Aman dipindah: boundary call ya, logic belum
- Tetap legacy adapter: ya

## Retry/Webhook
- Legacy functions: `ai_video_retry`, `ai_video_google_veo_webhook`
- Lokasi: `app.py`
- Dependencies: generate flow, retry policy, webhook secret
- Aman dipindah: boundary call ya, logic belum
- Tetap legacy adapter: ya

## Admin Endpoints
- Legacy functions: `admin_ai_video_jobs`, `admin_ai_video_job_detail`, `admin_ai_video_retry`, `admin_ai_video_cancel`, `admin_ai_video_cleanup`, `_require_admin`, `_cleanup_old_ai_video_files`
- Lokasi: `app.py`
- Dependencies: admin auth + DB + filesystem
- Aman dipindah: boundary call ya, logic belum
- Tetap legacy adapter: ya

## Ringkasan Keputusan 6H
- Perkenalkan `AiVideoService` sebagai boundary source untuk router modular.
- Introduce `legacy_ai_video_adapter` dengan lazy import `app.py`.
- Tidak memindahkan DB/provider/storage orchestration inti.
- Menjaga response JSON, status code, fallback/retry/credit behavior tetap kompatibel.

## TODO Next
- Phase 6G: pecah operasi DB ke repository.
- Lalu pindahkan run orchestration dari `app.py` ke service bertahap.
