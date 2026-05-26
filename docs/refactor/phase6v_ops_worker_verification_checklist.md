# Phase 6V Ops Worker Verification Checklist

Jalankan di VPS/server target untuk verifikasi apakah legacy mode masih dipakai.

## 1) Docker/Compose
```bash
docker compose ps
docker compose config | grep -i WORKER_MODE -n
docker ps --format '{{.Names}} {{.Command}}'
docker inspect <container_name> | grep -i WORKER_MODE
```

## 2) Proses manual
```bash
ps aux | grep worker_runner
ps aux | grep legacy_worker
ps aux | grep python
```

## 3) Cron
```bash
crontab -l
sudo crontab -l
grep -R "worker_runner" /etc/cron* /var/spool/cron 2>/dev/null || true
```

## 4) systemd
```bash
systemctl list-timers --all | grep -i worker
systemctl list-units --type=service | grep -i worker
grep -R "worker_runner" /etc/systemd/system /lib/systemd/system 2>/dev/null || true
```

## 5) Supervisor
```bash
sudo supervisorctl status
grep -R "worker_runner" /etc/supervisor* 2>/dev/null || true
```

## 6) Log
```bash
docker compose logs --tail=200 worker
docker compose logs --tail=200 backend
grep -R "Legacy worker mode" logs/ output/ 2>/dev/null || true
```

## Tujuan
- Mengetahui apakah mode legacy masih aktif.
- Menentukan command/env mana yang harus diubah saat cutover.
- Menyiapkan rollback evidence jika cutover gagal.
