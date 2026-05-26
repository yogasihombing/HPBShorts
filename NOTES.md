# NOTES HPBShorts

## Rutinitas Harian

```bash
# 0) Masuk folder project
cd /Users/macpensiunku/Desktop/OpenShorts/openshorts

# 1) Jalankan project (akses di http://localhost:8000)
docker compose up --build -d

# 2) Cek container jalan
docker compose ps

# 3) Lihat log kalau ada error / mau monitor
docker compose logs -f

# 4) Setelah edit fitur, rebuild agar perubahan muncul
docker compose up --build -d

# 5) Jika masih belum update, restart service utama
docker compose restart backend frontend nginx

# 6) Stop project setelah selesai pakai
docker compose down
```

## Quick Check (Opsional)

```bash
# cek status git
git status

# update dari repo (kalau ada perubahan di GitHub)
git pull
```

