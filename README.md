# UpDown — sayt monitoringi

Bir domen (`https://updown.devlabs.uz`) ostida ikki qism:

| Yo'l | Xizmat |
|---|---|
| `/` | **frontend** (Next.js) |
| `/api/*`, `/admin/*` | **backend** (Django REST + Celery + Telegram bot) |

Caddy ular oldida turadi, TLS (Let's Encrypt)ni o'zi oladi. Frontend API ga o'sha origin orqali murojaat qiladi — CORS kerak emas.

```
Brauzer ──▶ host Caddy (TLS) ──▶ frontend (Next.js :13000)
                         ├────▶ web (gunicorn :18000) ◀─▶ shared PostgreSQL
                         └────▶ Caddy (static :8082)
Telegram ─webhook────────────────▶ web          ◀─▶ Redis ◀─ worker ◀─ beat
```

## Production joylash (Docker)

Server talabi: Docker + Compose plugin, hostda ishlayotgan Caddy, mavjud PostgreSQL serveri va `updown.devlabs.uz` DNS yozuvi shu serverga qaragan. Azure NSG’da TCP 80/443 ochiq bo'lsin.

```bash
cp .env.example .env
nano .env        # DB_HOST/DB_NAME/DB_USER/DB_PASSWORD, SECRET_KEY, BOT_TOKEN va boshqalar
docker compose up -d --build
docker compose exec web python manage.py createsuperuser          # admin panel (/admin/) uchun
docker compose exec web python manage.py set_webhook https://updown.devlabs.uz/api/v1/bot/webhook/
```

Compose PostgreSQL konteynerini yaratmaydi. Serverdagi `/opt/postgres` Compose bilan birga ishlaganda, backend `shared_db_net` tarmog'i orqali `shared_postgres:5432` ga ulanadi. `.env` dagi `DB_NAME`, `DB_USER` va `DB_PASSWORD` UpDown uchun ajratilgan; boshqa PostgreSQL host ishlatilsa, `DB_HOST` va `DB_PORT` ni moslang. Host Caddy `/etc/caddy/Caddyfile` da `updown.devlabs.uz` uchun `/api/*` va `/admin/*` ni `127.0.0.1:18000` ga, `/static/*` ni `127.0.0.1:8082` ga, qolganini `127.0.0.1:13000` ga yo'naltirishi kerak. TLS sertifikatini host Caddy boshqaradi.

Tekshirish: `https://updown.devlabs.uz` (landing), `https://updown.devlabs.uz/api/v1/health/` (`{"status": "ok"}`),
botga `/start` yuboring va kodni saytda kiriting.

**Server joylashuvi (ixtiyoriy):** `sh deploy/update-geoip.sh && docker compose restart web`
(DB-IP Lite, CC BY 4.0 — landingda "IP Geolocation by DB-IP" havolasi kerak bo'ladi). Skript yuklab olish manzillari
serverda tekshirilmagan: ishlamasa, MaxMind GeoLite2 `.mmdb` fayllarini `./geoip/` ga qo'ying va `.env` yo'llarini moslang.
Bazasiz ham hammasi ishlaydi, faqat davlat/shahar ko'rinmaydi.

### Yangilash, log, zaxira

```bash
git pull && docker compose up -d --build         # migratsiya avtomatik
docker compose logs -f web worker beat
```

PostgreSQL zaxirasini mavjud serveringizdagi zaxiralash tartibi bilan oling.

### Muhim eslatmalar

- `NEXT_PUBLIC_*` o'zgarsa, frontendni qayta build qiling (`docker compose up -d --build frontend`).
- Caddy o'rniga serverdagi nginx ishlatilsa: `deploy/nginx.conf.example`. Proksi soni o'zgarsa (masalan Cloudflare), `NUM_PROXIES` ni moslang.
- Kunlik/cron jadvallar `MONITOR_TIMEZONE` (Toshkent) bo'yicha; frontend ham shunday ko'rsatadi (`frontend/lib/site.ts`).
- Landingdagi matnlar (FAQ'dagi "ochiq kodli" va h.k.) `frontend/lib/draft.ts` da; footer havolalari `NEXT_PUBLIC_GITHUB_URL`, `NEXT_PUBLIC_DOCS_URL`, `NEXT_PUBLIC_PRIVACY_URL`, `NEXT_PUBLIC_LICENSE` dan olinadi (bo'sh bo'lsa ko'rsatilmaydi).

## Lokal ishlab chiqish

`backend/README.md` (Django, Celery, bot) va `frontend/README.md` (Next.js) ga qarang.

## Testlar

```bash
cd backend && pip install -r requirements.txt -r requirements-dev.txt && python manage.py test   # 130 ta
cd frontend && npm ci && npx tsc --noEmit && npm run build
```
