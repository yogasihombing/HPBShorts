# Phase 6X Production Cutover Checklist

1. Backup DB terbaru tersedia.
2. Env production sudah diset:
   - `WORKER_MODE=ai_video`
   - `LEGACY_WORKER_ENABLED=false`
3. Jika ada worker service compose:
   - `docker compose ... up -d --build worker`
4. Jika worker via systemd:
   - `sudo systemctl restart <worker-service>`
5. Jika worker via supervisor:
   - `sudo supervisorctl restart <program>`
6. Jika worker via cron:
   - pastikan command mewarisi env `WORKER_MODE=ai_video`
7. Health checks pass:
   - `/api/health/live`
   - `/api/health/ready`
8. Smoke pass dengan requester unik:
   - `SMOKE_USER_ID=smoke_prod_$(date +%s) ... scripts/smoke_ai_video.py`
9. Video URL result pass:
   - `curl -I /videos/.../result.mp4` => `200`
10. Log tidak menunjukkan `Legacy worker mode`.
11. Rollback toggle siap:
   - `WORKER_MODE=legacy`
   - `LEGACY_WORKER_ENABLED=true`
12. PIC sign-off:
   - Nama:
   - Waktu:
   - Catatan:
