# Deploying PulseMonitor

> The steps below describe how to publish the project. They have **not** been executed yet for this
> repository; treat them as a guide.

## Option A — single VPS with Docker Compose (simplest)

1. Create a small VM (1 vCPU / 1–2 GB RAM is enough to start) with Docker and the Compose plugin.
2. Clone the repository and create the environment file:
   ```bash
   cp .env.example .env
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # paste as JWT_SECRET_KEY
   ```
   Set a strong `POSTGRES_PASSWORD`, and set `CORS_ORIGINS` / `FRONTEND_URL` to your public URL.
3. `docker compose up -d --build`
4. Put a TLS-terminating proxy in front of port 8080 (e.g. Caddy: `your.domain { reverse_proxy localhost:8080 }`)
   — the browser only needs the web container, which proxies `/api` (the API container publishes no port).
   With a proxy in front of Nginx, Nginx sees that proxy's address as the client IP, so every user would
   share one per-IP rate-limit bucket: add `set_real_ip_from <proxy address>;` and
   `real_ip_header X-Forwarded-For;` to `frontend/nginx.conf` (not tested yet).
5. Backups: schedule `docker compose exec db pg_dump -U $POSTGRES_USER $POSTGRES_DB > backup.sql`.

## Option B — managed platforms

| Piece | Example services |
|---|---|
| PostgreSQL | Neon, Supabase, Render PostgreSQL, Railway |
| Redis (≥ 6.2) | Upstash, Render Key Value, Railway |
| API + worker + beat | Render / Railway / Fly.io — three processes from `backend/Dockerfile`, overriding the command for worker and beat |
| Frontend | Vercel / Netlify / Cloudflare Pages with `VITE_API_URL=https://api.your.domain/api` — Vercel step by step (Portuguese): [DEPLOY_VERCEL.md](DEPLOY_VERCEL.md) |

When frontend and API are on different origins, add the frontend origin to `CORS_ORIGINS`.

Run **exactly one** Beat process. Workers can be scaled freely — the `SKIP LOCKED` claim and the
Redis lock prevent duplicate checks.

## Production checklist

- [ ] `ENVIRONMENT=production`, unique `JWT_SECRET_KEY`, strong database password
- [ ] HTTPS everywhere; API port not publicly exposed
- [ ] `CORS_ORIGINS` limited to the real frontend origin
- [ ] Database backups scheduled and restore tested
- [ ] Egress firewall on worker hosts as defence in depth for SSRF (deny RFC 1918 / metadata ranges)
- [ ] Log collection for API and workers
