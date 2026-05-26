# Phase 6D Audit - AI Video Schemas

## Existing schema inventory

### 1) `AiVideoGenerateRequest` (legacy)
- Old class: `AiVideoGenerateRequest`
- Old location: `app.py` (line ~4829)
- Used by endpoints:
  - `POST /api/ai-video/generate`
  - internal retry builder in `POST /api/ai-video/jobs/{job_id}/retry`
- Fields:
  - `prompt: str` (required)
  - `style: str = "cinematic"`
  - `aspectRatio: str = "9:16"`
  - `duration: int = 5`
  - `resolution: str = "720p"`
  - `withAudio: bool = True`
- JSON field names: same camelCase (`aspectRatio`, `withAudio`)
- Compatibility risk: low (directly used by frontend payload)

### 2) `AiVideoGenerationJob` (legacy internal shape class)
- Old class: `AiVideoGenerationJob`
- Old location: `app.py` (line ~4838)
- Used by endpoints: indirectly as output shape reference (runtime still dict-based)
- Fields include: `id`, `prompt`, `enhancedPrompt`, `style`, `aspectRatio`, `duration`, `resolution`, `withAudio`, `status`, `progress`, `videoUrl`, `thumbnailUrl`, `errorMessage`, `createdAt`, `completedAt`
- Compatibility risk: medium (runtime returns dict via formatter, not model serialization)

### 3) Dict response shape for generate
- Endpoint: `POST /api/ai-video/generate`
- Current success response: `{"jobId":"...","status":"queued"}`
- Error response shape: `{"errorCode":"...","message":"...","details":...,"detail":"..."}`
- Compatibility risk: low if fields preserved

### 4) Dict response shape for status
- Endpoint: `GET /api/ai-video/status/{job_id}`
- Produced by `_format_ai_video_response`
- Fields: `jobId,status,progress,videoUrl,thumbnailUrl,errorMessage,errorCode,retryCount,createdAt,completedAt,prompt`
- Compatibility risk: low if fields remain optional where currently nullable

### 5) Dict response shape for history
- Endpoint: `GET /api/ai-video/history`
- Shape: `{"jobs": [AiVideoStatus-like item]}`
- Query: `limit` default 20
- Compatibility risk: low

### 6) Dict response shape for usage
- Endpoint: `GET /api/ai-video/usage`
- Fields: `dailyLimit,usedToday,remainingToday,creditBalance,requireCredit`
- Compatibility risk: low

### 7) Dict response shape for retry
- Endpoint: `POST /api/ai-video/jobs/{job_id}/retry`
- Success: same as generate response
- Error: same error payload shape
- Compatibility risk: low

### 8) Dict response shape for webhook
- Endpoint: `POST /api/ai-video/webhook/google-veo`
- Success: `{"ok":true,"received":true,"event":...}`
- Compatibility risk: low

### 9) Admin response shapes
- `GET /api/admin/ai-video/jobs`: `{jobs, total, summary}`
- `GET /api/admin/ai-video/jobs/{job_id}`: single status-like item
- `POST /api/admin/ai-video/jobs/{job_id}/retry`: generate-like response or error
- `POST /api/admin/ai-video/jobs/{job_id}/cancel`: `{jobId,status}`
- `POST /api/admin/ai-video/cleanup`: `{scanned,removed}`
- Compatibility risk: medium (response is dict from legacy functions)

## Internal entity/dict shapes observed
- `_job_row_to_dict` and `_format_ai_video_response` in `app.py` remain the source for current API JSON.
- AI Video error payload created by `_ai_error_response` (`errorCode`, `message`, `details`, `detail`) with `X-Error-Code` header.

## Migration decision in Phase 6D
- Create comprehensive modular schemas in `backend/app/schemas/ai_video.py`.
- Keep legacy business logic in `app.py` unchanged.
- Use schema classes in modular routers (request model + response model annotations), while handlers still delegate to legacy services.
- Keep legacy classes in `app.py` for safety and to avoid brittle white-box breakage.
