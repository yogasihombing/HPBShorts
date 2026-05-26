# AI Video Operational SOP

## 1. Tujuan SOP
SOP ini digunakan untuk operasional harian fitur AI Video Generator di production, meliputi:
- generate video
- monitoring job
- analisis error
- fallback mode
- real provider mode
- backup
- rollback
- cost control
- incident response

Tujuan utama: menjaga fitur stabil, biaya terkontrol, dan respon cepat saat incident.

## 2. Role & Responsibility
- Admin Operasional:
  - Menjalankan checklist harian/mingguan.
  - Monitoring job failed/completed.
  - Menjalankan smoke test dan backup rutin.
- Developer/Engineer:
  - Menangani bug, error provider mapping, dan issue integrasi.
  - Melakukan patch, deploy, dan rollback teknis.
- PIC Infrastruktur:
  - Menjaga Docker, Nginx, SSL, DNS, firewall, resource server.
  - Menjaga database, storage, dan observability dasar.
- PIC Finance/Cost Control:
  - Memantau biaya provider AI dan pola konsumsi kredit.
  - Menyetujui perubahan limit/quota/cost config.
- PIC Content/Creative:
  - Meninjau prompt yang sering gagal/safety rejected.
  - Menyesuaikan template prompt agar lolos safety dan sesuai tujuan konten.

## 3. Mode Operasi
- Fallback Mode:
  - `AI_VIDEO_USE_FALLBACK=true`
  - Dipakai untuk demo, backup operasional, atau saat provider real bermasalah.
- Real Provider Mode:
  - `AI_VIDEO_USE_FALLBACK=false`
  - `AI_VIDEO_PROVIDER=google_veo`
  - Dipakai untuk produksi real AI video saat API key/quota provider siap.

Kapan digunakan:
- Gunakan fallback saat go-live awal, incident provider, atau cost emergency.
- Gunakan real provider untuk operasi normal setelah health, quota, dan cost terkontrol.

## 4. Daily Operation Checklist
Checklist harian:
- Cek readiness:
```bash
curl https://app.your-domain.com/api/health/ready
```
- Cek status container:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml ps
```
- Cek failed jobs (admin):
```bash
curl -H "X-Admin-Api-Key: <ADMIN_API_KEY>" "https://app.your-domain.com/api/admin/ai-video/jobs?status=failed&limit=20"
```
- Cek disk/storage:
```bash
df -h
docker system df
```
- Cek usage/quota endpoint:
```bash
curl https://app.your-domain.com/api/ai-video/usage
```
- Cek log error backend:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=120 backend
```
- Cek SSL berkala:
```bash
sudo certbot certificates
```
- Cek backup terakhir:
```bash
ls -lh backups/ | tail -n 5
```

## 5. Weekly Operation Checklist
- Jalankan backup manual:
```bash
./scripts/backup_db.sh
```
- Validasi file backup:
```bash
latest=$(ls -1t backups/*.sql.gz | head -n1)
gzip -t "$latest"
```
- Cek pertumbuhan disk/volume:
```bash
df -h
docker system df
```
- Review jumlah job generated (completed vs failed).
- Review biaya provider dashboard.
- Review failure rate mingguan.
- Cek certbot dry-run jika diperlukan:
```bash
sudo certbot renew --dry-run
```
- Review prompt yang sering gagal/safety rejected.
- Jalankan cleanup file lama jika diperlukan.

## 6. Monthly Operation Checklist
- Review total biaya provider AI bulanan.
- Review `AI_VIDEO_DAILY_LIMIT` berdasarkan traffic aktual.
- Review skema credit/cost (5s/8s/10s/1080p/audio).
- Uji restore backup di staging.
- Review dependency/security update (OS, Docker image, libs).
- Cek status domain/SSL expiry horizon.
- Review storage lifecycle policy (S3/R2/local retention).

## 7. Melihat dan Menangani Job AI Video
Status job:
- `queued`: job sudah diterima, menunggu proses.
- `processing`: job sedang diproses provider/background task.
- `completed`: video selesai dan tersedia.
- `failed`: job gagal, perlu analisis error.
- `cancelled` (jika ada): job dibatalkan manual/admin.

### Tabel Error dan Tindakan
| error_code | Arti | Tindakan Admin | Retry? | Ubah Prompt? | Refund Credit? | Eskalasi Dev? |
|---|---|---|---|---|---|---|
| `invalid_prompt` | Prompt tidak valid | Minta user perbaiki prompt | Tidak langsung | Ya | Ya / jangan potong | Ya jika berulang |
| `safety_rejected` | Prompt ditolak safety | Minta user ganti prompt | Tidak otomatis | Ya | Umumnya refund/tidak potong | Ya jika false positive |
| `quota_exceeded` | Kuota provider habis | Tunda, cek billing/quota | Setelah quota pulih | Tidak wajib | Tidak | Ya (infra/cost) |
| `daily_limit_exceeded` | Batas harian internal habis | Informasikan tunggu reset | Tidak saat ini | Tidak | Tidak | Tidak |
| `insufficient_credit` | Credit user tidak cukup | Minta top-up / turunkan konfigurasi | Setelah credit cukup | Tidak | Tidak | Tidak |
| `provider_timeout` | Provider timeout | Coba ulang terbatas | Ya | Tidak | Pertimbangkan refund | Ya jika masif |
| `provider_network_error` | Gagal koneksi ke provider | Cek network/latency | Ya | Tidak | Pertimbangkan refund | Ya |
| `provider_unknown_error` | Error provider tidak terklasifikasi | Cek log detail backend | Ya (hati-hati) | Tergantung | Pertimbangkan refund | Ya |
| `storage_error` | Gagal simpan/upload video | Cek disk/bucket/credential | Ya setelah fix | Tidak | Ya jika video tidak tersedia | Ya |

## 8. Kontrol Biaya Provider AI
Parameter biaya/limit utama:
- `AI_VIDEO_DAILY_LIMIT`
- `AI_VIDEO_REQUIRE_CREDIT`
- `AI_VIDEO_COST_5S`
- `AI_VIDEO_COST_8S`
- `AI_VIDEO_COST_10S`
- `AI_VIDEO_COST_1080P_MULTIPLIER`
- `AI_VIDEO_WITH_AUDIO_EXTRA`

Rekomendasi awal production:
- Aktifkan real provider untuk admin/internal dulu.
- Set daily limit kecil terlebih dahulu.
- Default durasi 5 detik.
- Default resolusi 720p.
- Audio opsional.
- Real-provider smoke cukup 1x saat go-live validation.

Emergency cost stop:
- Opsi 1: pindah fallback mode
- Opsi 2: set daily limit ke 0 sementara
- Restart backend

Command cepat:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build backend
```

Audit biaya:
- Cek completed jobs per hari.
- Cek pola durasi/resolusi/audio paling sering.
- Cek failed jobs yang tetap memakan biaya.
- Cocokkan dengan billing dashboard provider.

## 9. Incident Response
### 9.1 Website tidak bisa dibuka
- Symptom: domain tidak load / timeout.
- Kemungkinan: DNS, Nginx host, container frontend/nginx down.
- Cek:
```bash
dig app.your-domain.com
sudo systemctl status nginx
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml ps
curl -I https://app.your-domain.com
```
- Tindakan cepat: perbaiki DNS/Nginx/container lalu re-check health.
- Eskalasi: PIC Infrastruktur + Developer.

### 9.2 `/api/health/ready` gagal
- Symptom: live ok, ready fail.
- Kemungkinan: DB/storage/env config bermasalah.
- Cek:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=200 backend
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=120 db
python3 scripts/validate_production_env.py
```
- Tindakan cepat: perbaiki env/config, restart backend.
- Eskalasi: Developer + PIC Infrastruktur.

### 9.3 Generate video stuck di processing
- Symptom: status tidak selesai dalam waktu wajar.
- Kemungkinan: provider lambat, timeout, worker terganggu.
- Cek job status/admin logs/provider operation id.
- Tindakan cepat: retry aman jika bukan safety/invalid.
- Eskalasi: Developer.

### 9.4 Semua generate gagal
- Symptom: failure rate mendadak 100%.
- Kemungkinan: API key invalid, quota habis, provider outage.
- Cek:
```bash
curl https://app.your-domain.com/api/health/ready
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=200 backend
```
- Tindakan cepat: aktifkan fallback mode, informasikan user internal.
- Eskalasi: Developer + PIC Cost Control.

### 9.5 Video completed tapi tidak bisa diputar
- Symptom: status completed tapi player gagal.
- Kemungkinan: routing `/videos`, storage URL, MIME/proxy.
- Cek videoUrl langsung di browser/curl, cek log nginx/backend.
- Tindakan cepat: validasi file exist/storage key, perbaiki proxy/storage.
- Eskalasi: PIC Infrastruktur + Developer.

### 9.6 Database error
- Symptom: ready fail, query error, connection refused.
- Cek:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs --tail=200 db
df -h
```
- Tindakan cepat: pastikan db up, disk cukup, env DB benar.
- Restore production hanya dengan approval.
- Eskalasi: PIC Infrastruktur + Developer.

### 9.7 SSL expired/error
- Symptom: browser warning sertifikat.
- Cek:
```bash
sudo certbot certificates
sudo certbot renew --dry-run
sudo nginx -t
sudo systemctl reload nginx
```
- Tindakan cepat: renew cert, reload nginx.
- Eskalasi: PIC Infrastruktur.

## 10. Backup dan Restore
Backup:
```bash
./scripts/backup_db.sh
ls -lh backups/
latest=$(ls -1t backups/*.sql.gz | head -n1)
gzip -t "$latest"
```

Prinsip:
- Backup harus disalin keluar VPS (offsite).
- Restore production hanya dengan approval.
- Restore sebaiknya diuji di staging terlebih dahulu.

## 11. Rollback
Kapan rollback:
- Deploy baru menyebabkan health fail/error kritis.
- Failure rate melonjak dan tidak bisa dipulihkan cepat.

Rollback script:
```bash
./scripts/rollback_production.sh <previous_commit> https://app.your-domain.com
```

Rollback manual:
```bash
git checkout <previous_commit>
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
curl https://app.your-domain.com/api/health/ready
```

Verifikasi pasca rollback:
- Health live/ready PASS.
- Smoke fallback PASS.
- Error rate kembali normal.
