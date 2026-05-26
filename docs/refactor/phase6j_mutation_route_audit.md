# Phase 6J Mutation Route Audit

## 1) `ai_video_generate` (`POST /api/ai-video/generate`)
- Lokasi lama: `app.py::ai_video_generate`
- Input: `AiVideoGenerateRequest`, `Request`
- Identity: `_get_requester_identity` (X-User-Id atau IP+UA hash)
- Validation:
  - prompt length (10..1000)
  - style/aspectRatio/duration/resolution enum
  - provider harus `google_veo`
  - moderation `_moderate_prompt`
- Credit & limit:
  - usage row upsert per hari
  - daily limit check (`AI_VIDEO_DAILY_LIMIT`)
  - estimate credit `_estimate_credit_cost`
  - insufficient credit check jika `AI_VIDEO_REQUIRE_CREDIT`
  - deduct credit setelah job accepted
- Job creation:
  - generate `job_id`
  - build enhanced prompt (`build_enhanced_video_prompt`)
  - write `ai_video_jobs` in-memory + `_write_ai_video_status` (persist DB)
  - audit `create_job`
- Dispatch:
  - instantiate provider
  - `asyncio.create_task(_run_ai_video_job(job_id, provider))`
- Response sukses: `{"jobId": "...", "status": "queued"}`
- Error shape: `_ai_error_response` (`errorCode`, `message`, `details`, `detail`)
- DB writes: jobs, usage (generated+credit), wallet adjust
- Risiko: tinggi (coupling credit/refund/runner)

## 2) `ai_video_retry` (`POST /api/ai-video/jobs/{job_id}/retry`)
- Lokasi lama: `app.py::ai_video_retry`
- Input: `job_id`, `Request`
- Identity: requester-scoped check
- Eligibility:
  - source job exists + owned by requester
  - status must failed
  - blocked for `safety_rejected`/`invalid_prompt`
  - max retry `AI_VIDEO_MAX_RETRY`
- Flow:
  - construct request from source job
  - call `ai_video_generate`
  - set `originalJobId`, increment `retryCount`
- Response sukses: `{"jobId": "...", "status": "queued"}`
- Error shape: `_ai_error_response`
- Risiko: sedang-tinggi (depends generate semantics)

## 3) `admin_ai_video_cancel` (`POST /api/admin/ai-video/jobs/{job_id}/cancel`)
- Lokasi lama: `app.py::admin_ai_video_cancel`
- Auth: `_require_admin` (401/403/503)
- Flow:
  - load job (memory/DB)
  - if completed/failed -> return current
  - else set failed + cancelled error + timestamps
  - persist status + audit
- Response: `{"jobId": "...", "status": "failed|completed|..."}`
- Risiko: sedang (state transition + audit)

## 4) `admin_ai_video_cleanup` (`POST /api/admin/ai-video/cleanup`)
- Lokasi lama: `app.py::admin_ai_video_cleanup`, helper `_cleanup_old_ai_video_files`
- Auth: `_require_admin`
- Flow:
  - scan `output/ai_video_*`
  - remove older than retention days
  - skip active jobs (`queued`,`processing`)
- Response: `{"scanned": n, "removed": m}`
- Risiko: tinggi (destructive FS behavior)

## Compatibility Notes
- Daily limit, credit deduct/refund semantics harus dipertahankan.
- Error payload must stay backward-compatible.
- Admin auth behavior tetap di route/legacy helper.
- Cleanup tetap paling aman didelegasikan ke legacy flow pada fase ini.
