# Backup & Restore Runbook

## Backup manual
```bash
./scripts/backup_db.sh
```
- Output tersimpan ke folder `backups/` dengan nama timestamp.
- Folder backup tidak di-commit ke git.

## Restore manual
```bash
./scripts/restore_db.sh backups/ai_video_db_YYYYMMDD_HHMMSS.sql.gz
```
- Script akan meminta konfirmasi `RESTORE`.
- Pastikan aplikasi dalam kondisi maintenance saat restore.

## Jadwal cron backup harian (contoh)
```cron
0 2 * * * cd /opt/openshorts && /bin/bash scripts/backup_db.sh >> /var/log/ai-video-backup.log 2>&1
```

## Copy backup keluar VPS
- Gunakan object storage, rsync, atau SCP ke lokasi eksternal.
- Jangan simpan backup hanya di VPS yang sama.

## Basic restore procedure
1. Stop write traffic jika memungkinkan.
2. Jalankan `restore_db.sh`.
3. Jalankan health check:
   - `/api/health/live`
   - `/api/health/ready`
4. Jalankan smoke test.

## Warning
- Jangan commit backup, `.env`, API key, signed URL ke repository.
