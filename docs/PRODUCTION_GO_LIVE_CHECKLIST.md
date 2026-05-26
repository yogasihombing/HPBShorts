# Production Go-Live Checklist

- [ ] DNS `app.your-domain.com` sudah resolve ke IP VPS
- [ ] HTTPS aktif (sertifikat valid)
- [ ] HTTP redirect ke HTTPS
- [ ] CORS hanya domain production
- [ ] `ADMIN_API_KEY` kuat
- [ ] `ENABLE_API_DOCS=false`
- [ ] Mode fallback sesuai keputusan (`AI_VIDEO_USE_FALLBACK`)
- [ ] Provider API key valid jika fallback false
- [ ] Daily limit aktif
- [ ] Credit setting sesuai kebutuhan bisnis
- [ ] Storage production siap (local/s3)
- [ ] Backup database berhasil
- [ ] Restore procedure terdokumentasi dan pernah diuji
- [ ] Smoke test sukses
- [ ] Rollback command siap
- [ ] Monitoring/logging bisa diakses
- [ ] Database tidak diekspos public
- [ ] Secret tidak ada di git

## One-command Go-Live Evidence Collection

Fallback-only:
```bash
APP_DOMAIN=app.your-domain.com \
PUBLIC_BASE_URL=https://app.your-domain.com \
DEPLOY_PROJECT_NAME=hpb_ai_video \
RUN_REAL_PROVIDER_SMOKE=false \
./scripts/collect_go_live_evidence.sh
```

Real provider (sekali):
```bash
APP_DOMAIN=app.your-domain.com \
PUBLIC_BASE_URL=https://app.your-domain.com \
DEPLOY_PROJECT_NAME=hpb_ai_video \
RUN_REAL_PROVIDER_SMOKE=true \
./scripts/collect_go_live_evidence.sh
```

Verifier:
```bash
python3 scripts/verify_go_live_report.py
```
