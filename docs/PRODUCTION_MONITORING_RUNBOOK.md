# Production Monitoring Runbook

## Container status
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml ps
```

## Logs
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs -f nginx
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs -f backend
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml logs -f db
```

## Health
```bash
curl https://app.your-domain.com/api/health/live
curl https://app.your-domain.com/api/health/ready
```

## Failed AI job check (admin)
```bash
curl -H "X-Admin-Api-Key: <ADMIN_API_KEY>" "https://app.your-domain.com/api/admin/ai-video/jobs?status=failed&limit=20"
```

## Disk and docker usage
```bash
df -h
docker system df
```

## Volume size check
- Periksa pemakaian volume `db_data`, `ai_video_output`, `uploads_data`.

## Provider/storage troubleshooting
- Cek log backend untuk kategori error: quota, safety, network, storage upload.
- Pastikan quota provider dan credit internal masih tersedia.

## Certbot / Nginx
```bash
sudo certbot renew --dry-run
sudo systemctl status nginx
sudo nginx -t
```
