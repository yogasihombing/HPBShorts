# AI Video Feature Guide

## Fallback mode
- Set `AI_VIDEO_USE_FALLBACK=true`
- Tidak butuh provider key.

## Real provider mode
- Set `AI_VIDEO_USE_FALLBACK=false`
- Isi `AI_VIDEO_PROVIDER_API_KEY`
- Gunakan `AI_VIDEO_PROVIDER=google_veo`

## Storage local
- `AI_VIDEO_STORAGE_PROVIDER=local`
- File disajikan dari `/videos/...`

## Storage S3/R2
- `AI_VIDEO_STORAGE_PROVIDER=s3`
- Isi bucket/region/endpoint/access key/secret/public base URL.

## Manual test
1. Buka tab AI Video.
2. Cek `/api/ai-video/usage`.
3. Generate prompt valid.
4. Poll status sampai selesai.
5. Verifikasi history dan download.

## Test command
- Backend syntax: `python3 -m py_compile app.py`
- Unit test: `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`
- Frontend build: `cd dashboard && npm run build`
- E2E: `cd dashboard && npm run test:e2e`

## Known limitations
- Provider capability (durasi/resolusi/audio) bisa berbeda antar akun/model.
- Webhook provider masih placeholder; polling tetap utama.

## Troubleshooting
- API key kosong: cek `AI_VIDEO_PROVIDER_API_KEY`.
- Quota exceeded: tunggu reset/upgrade quota provider.
- Safety rejected: revisi prompt.
- Storage config missing: lengkapi env S3/R2.
- Video URL tidak bisa diputar: cek file upload/storage URL dan CORS.
