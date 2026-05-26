# VPS HTTPS Deployment (Host Nginx + Docker Stack)

## 1) Install host-level Nginx + Certbot
```bash
sudo apt update
sudo apt install nginx certbot python3-certbot-nginx -y
```

## 2) DNS and firewall
- Pastikan A record `app.your-domain.com` mengarah ke IP VPS.
- Buka port 80 dan 443:
```bash
sudo ufw allow OpenSSH
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable
sudo ufw status
```

## 3) Run docker stack (bound to localhost)
- Gunakan `docker-compose.prod.yml` yang bind nginx docker ke `127.0.0.1:${APP_HTTP_PORT}:80`.
- Public traffic hanya lewat host-level Nginx.

## 4) Install VPS site config
```bash
sudo cp deploy/nginx/vps-site.conf /etc/nginx/sites-available/ai-video.conf
sudo ln -s /etc/nginx/sites-available/ai-video.conf /etc/nginx/sites-enabled/ai-video.conf
sudo nginx -t
sudo systemctl reload nginx
```

## 5) Test HTTP first
```bash
curl -I http://app.your-domain.com
```
Harus redirect ke HTTPS setelah TLS aktif.

## 6) Issue certificate
```bash
sudo certbot --nginx -d app.your-domain.com
```

## 7) Test auto-renewal
```bash
sudo certbot renew --dry-run
```

## 8) Validate HTTPS
```bash
curl -I https://app.your-domain.com
curl https://app.your-domain.com/api/health/live
curl https://app.your-domain.com/api/health/ready
```

## Notes
- Jangan expose port `5432`, `8000`, `5175` ke public.
- Port `8080` internal docker sebaiknya bind `127.0.0.1` saja.
- Jangan simpan secret di repo.
