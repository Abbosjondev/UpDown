# UpDown — sayt monitoringi

Bir domen (`https://updown.devlabs.uz`) ostida ikki qism:

| Yo'l | Xizmat |
|---|---|
| `/` | **frontend** (Next.js) |
| `/api/*`, `/admin/*` | **backend** (Django REST + Celery + Telegram bot) |

Caddy ular oldida turadi, TLS (Let's Encrypt)ni o'zi oladi. Frontend API ga o'sha origin orqali murojaat qiladi — CORS kerak emas.

```
Brauzer ──▶ Caddy ─┬─▶ frontend (Next.js :3000)
                   └─▶ web (gunicorn :8000) ◀─▶ mavjud PostgreSQL
Telegram ─webhook─▶ web                      ◀─▶ Redis ◀─ worker (Celery) ◀─ beat
```

## Production joylash (Docker)

Server talabi: Docker + Compose plugin, mavjud PostgreSQL serveri, 80/443 portlar bo'sh, `updown.devlabs.uz` A/AAAA yozuvi shu serverga qaragan.

```bash
cp .env.example .env
nano .env        # DB_HOST/DB_NAME/DB_USER/DB_PASSWORD, SECRET_KEY, BOT_TOKEN va boshqalar
docker compose up -d --build
docker compose exec web python manage.py createsuperuser          # admin panel (/admin/) uchun
docker compose exec web python manage.py set_webhook https://updown.devlabs.uz/api/v1/bot/webhook/
```

Compose PostgreSQL konteynerini yaratmaydi. `.env` dagi `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` va `DB_PASSWORD` ni mavjud server sozlamalariga moslang. PostgreSQL shu Docker hostida bo'lsa, `host.docker.internal` dan foydalaning; boshqa server bo'lsa `DB_HOST` ga uning manzili/IP sini yozing. PostgreSQL Docker tarmog'idan keladigan ulanishlarga ruxsat berishi (`listen_addresses`, `pg_hba.conf` va firewall) va ko'rsatilgan baza/foydalanuvchi oldindan mavjud bo'lishi kerak.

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
