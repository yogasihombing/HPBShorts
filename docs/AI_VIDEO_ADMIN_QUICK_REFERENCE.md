# AI Video Admin Quick Reference

## 1) Health Check
```bash
curl https://app.your-domain.com/api/health/live
curl https://app.your-domain.com/api/health/ready
```

## 2) Container Status
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml ps
```

## 3) Logs
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=120 backend
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=120 nginx
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=120 db
```

## 4) Smoke Test
Fallback/public:
```bash
SMOKE_BASE_URL=https://app.your-domain.com ./.venv/bin/python scripts/smoke_ai_video.py
```

Real provider (sekali):
```bash
SMOKE_BASE_URL=https://app.your-domain.com SMOKE_USE_REAL_PROVIDER=true SMOKE_TIMEOUT_SECONDS=600 ./.venv/bin/python scripts/smoke_ai_video.py
```

## 5) Fallback ON/OFF
- ON (mode aman): `.env` -> `AI_VIDEO_USE_FALLBACK=true`
- OFF (provider real): `.env` -> `AI_VIDEO_USE_FALLBACK=false`

Apply perubahan:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build backend
```

## 6) Backup
```bash
./scripts/backup_db.sh
ls -lh backups/
latest=$(ls -1t backups/*.sql.gz | head -n1)
gzip -t "$latest"
```

## 7) Rollback
```bash
./scripts/rollback_production.sh <previous_commit> https://app.your-domain.com
```

Manual:
```bash
git checkout <previous_commit>
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
curl https://app.your-domain.com/api/health/ready
```

## 8) Error Code & Tindakan Cepat
- `invalid_prompt`: minta user perbaiki prompt, jangan retry otomatis.
- `safety_rejected`: ubah prompt, jangan retry otomatis.
- `quota_exceeded`: cek billing/quota provider, retry setelah pulih.
- `daily_limit_exceeded`: tunggu reset atau naikkan limit sesuai approval.
- `insufficient_credit`: minta top-up atau turunkan konfigurasi.
- `provider_timeout`: retry terbatas, cek kestabilan jaringan/provider.
- `provider_network_error`: cek network dan status provider.
- `provider_unknown_error`: cek log backend, eskalasi developer.
- `storage_error`: cek disk/bucket/credential, retry setelah fix.
