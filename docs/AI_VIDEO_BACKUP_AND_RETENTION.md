# AI Video Backup and Retention

## Backup PostgreSQL
- Gunakan `pg_dump` harian untuk database produksi.
- Simpan backup terenkripsi di storage terpisah.
- Contoh: `pg_dump -h <host> -U <user> -d <db> > backup.sql`

## Backup Object Storage
- Jika memakai S3/R2, backup bucket `ai-video/` sesuai kebutuhan bisnis.
- Terapkan versioning/lifecycle policy di bucket.

## Retention Video Result
- Gunakan `AI_VIDEO_RETENTION_DAYS` untuk cleanup file lokal lama.
- Jalankan endpoint admin cleanup berkala.

## Cleanup Local Files
- Endpoint: `POST /api/admin/ai-video/cleanup`
- Pastikan job `queued/processing` tidak ikut terhapus.

## Restore Basic
1. Restore dump PostgreSQL.
2. Pastikan env koneksi database benar.
3. Restart backend.
4. Verifikasi `/api/health/ready`.

## Jangan Backup ke Repo
- `.env`
- API key provider
- admin key
- signed URL
- secret webhook
