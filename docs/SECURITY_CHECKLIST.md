# Security Checklist

- [ ] `ADMIN_API_KEY` kuat dan diputar berkala.
- [ ] `AI_VIDEO_PROVIDER_API_KEY` tidak ada di repo.
- [ ] CORS production hanya domain resmi (`ALLOWED_ORIGINS`).
- [ ] API docs disable di production jika tidak perlu.
- [ ] Daily rate limit aktif.
- [ ] Credit mode sesuai kebutuhan bisnis.
- [ ] `AI_VIDEO_WEBHOOK_SECRET` aktif jika webhook dipakai.
- [ ] Bucket storage tidak public sembarangan.
- [ ] Signed URL expiry wajar.
- [ ] Nginx security headers aktif.
- [ ] Database tidak di-expose ke public internet.
- [ ] Backup terenkripsi dan akses terbatas.
