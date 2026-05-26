# Phase 6L Route Source Verification

Verifikasi source endpoint dilakukan pada `backend.app.main:app` (modular) dan `app:app` (legacy) untuk endpoint AI Video/Admin + Health.

## Modular Route Ownership (current)

| Method | Path | Endpoint Function | Module | Source |
|---|---|---|---|---|
| GET | `/api/health` | `health_full` | `backend.app.api.routes.health` | modular |
| GET | `/api/health/live` | `health_live` | `backend.app.api.routes.health` | modular |
| GET | `/api/health/ready` | `health_ready` | `backend.app.api.routes.health` | modular |
| POST | `/api/ai-video/generate` | `ai_video_generate` | `backend.app.api.routes.ai_video` | modular |
| GET | `/api/ai-video/status/{job_id}` | `ai_video_status` | `backend.app.api.routes.ai_video` | modular |
| GET | `/api/ai-video/history` | `ai_video_history` | `backend.app.api.routes.ai_video` | modular |
| GET | `/api/ai-video/usage` | `ai_video_usage` | `backend.app.api.routes.ai_video` | modular |
| POST | `/api/ai-video/jobs/{job_id}/retry` | `ai_video_retry` | `backend.app.api.routes.ai_video` | modular |
| POST | `/api/ai-video/webhook/google-veo` | `ai_video_google_veo_webhook` | `backend.app.api.routes.ai_video` | modular |
| GET | `/api/admin/ai-video/jobs` | `admin_ai_video_jobs` | `backend.app.api.routes.admin_ai_video` | modular |
| GET | `/api/admin/ai-video/jobs/{job_id}` | `admin_ai_video_job_detail` | `backend.app.api.routes.admin_ai_video` | modular |
| POST | `/api/admin/ai-video/jobs/{job_id}/retry` | `admin_ai_video_retry` | `backend.app.api.routes.admin_ai_video` | modular |
| POST | `/api/admin/ai-video/jobs/{job_id}/cancel` | `admin_ai_video_cancel` | `backend.app.api.routes.admin_ai_video` | modular |
| POST | `/api/admin/ai-video/cleanup` | `admin_ai_video_cleanup` | `backend.app.api.routes.admin_ai_video` | modular |

## Duplicate Route Detection

Semua endpoint di atas juga masih ada di `app.py` (legacy), sehingga ada duplicate route pada level definisi.

- Winner runtime (request ke `backend.app.main:app`): **modular router** menang karena di-include sebelum `app.mount("/", legacy.app)`.
- Legacy duplicate tetap dipertahankan sementara sebagai compatibility fallback.

## Risk Assessment
- Risiko saat ini: low-to-medium, karena precedence sudah jelas.
- Risiko jika mount order berubah: high (route ownership bisa kembali ke legacy).

## Next Safe Step
- Phase 6M: migrasi white-box tests dari internal `app.py`, lalu nonaktifkan duplicate legacy route AI Video/Admin secara bertahap.
