# Uptime Monitor

Veb-saytlar ishlashini nazorat qiluvchi tizim. Django + DRF + Celery + Redis + Telegram bot.

- Foydalanuvchi **Telegram bot orqali** (telefon raqam + bir martalik kod) tizimga kiradi.
- Monitorlar (URL, HTTP metod, header/body, cron jadval) REST API orqali boshqariladi.
- Celery har daqiqada "vaqti kelgan" monitorlarni tekshiradi, natijani saqlaydi.
- Sayt ketma-ket bir necha marta javob bermasa — Telegramga **🔴 DOWN** xabari, qayta tiklansa **🟢 UP** xabari yuboriladi.

## Arxitektura

```
Telegram ──webhook──▶ tgbot (aiogram) ──OTP──▶ Redis ◀── users (JWT login)
                                                  ▲
Celery beat ─▶ check_all_monitors ─▶ check_single_monitor ─▶ PingLog (DB)
                                          └─▶ send_telegram_message ─▶ Telegram
```

## Ishga tushirish

```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # va to'ldiring
docker compose up -d redis                            # yoki o'zingizdagi Redis
python manage.py migrate
python manage.py createsuperuser                      # ixtiyoriy (admin panel uchun)
```

Keyin **alohida terminallarda**:

```bash
python manage.py runserver                            # 1) API
celery -A config worker -l info                       # 2) Tekshiruvlarni bajaruvchi worker
celery -A config beat -l info                         # 3) Jadval (har 60 soniyada tekshiruvchi)
python manage.py run_bot                              # 4) Bot (lokal, polling rejimi) — webhook o'rniga
```

> Windows da Celery worker uchun: `celery -A config worker -l info -P solo`

### Telegram botni ulash

* **Lokal ishlab chiqish:** `python manage.py run_bot` (HTTPS va domen kerak emas).
* **Production (webhook):** `.env` da `TELEGRAM_WEBHOOK_SECRET` ni to'ldiring, so'ng:
  ```bash
  python manage.py set_webhook https://SIZNING-DOMEN/api/v1/bot/webhook/
  ```
  Secretsiz webhook so'rovlari **rad etiladi** (403/503)

## API

Barcha monitor endpointlari `Authorization: Bearer <access>` talab qiladi.

| Metod | Manzil | Tavsif |
|---|---|---|
| POST | `/api/v1/auth/telegram-otp/` | `{"code": "123456"}` (6 xonali) → `access`, `refresh`, `user` |
| POST | `/api/v1/auth/token/` | username/parol bilan kirish (admin uchun) |
| POST | `/api/v1/auth/token/refresh/` | `{"refresh": "..."}` → yangi `access` va yangi `refresh` (har yangilashda almashadi) |
| GET | `/api/v1/monitors/overview/` | bosh sahifa uchun: barcha monitorlar + oxirgi 24 log + `uptime_24h` (bitta so'rovda) |
| GET/POST | `/api/v1/monitors/` | ro'yxat / yaratish (bir xil URL + metod takrorlanmaydi) |
| GET/PUT/PATCH/DELETE | `/api/v1/monitors/{id}/` | bitta monitor |
| GET | `/api/v1/monitors/{id}/logs/` | ping loglari (sahifalangan, `?page=&page_size=`, eng ko'pi 2000; har logda `status`: `UP`/`DOWN`) |
| GET | `/api/v1/monitors/{id}/stats/` | 24 soat / 7 / 30 kun uchun uptime % va o'rtacha javob vaqti |
| POST | `/api/v1/monitors/{id}/check-now/` | tekshiruvni navbatga qo'yadi (`202`); natija logda paydo bo'ladi |
| POST | `/api/v1/public/check/` | **kirishsiz**: `{"target": "example.com"}` → holat, javob vaqti, SSL muddati, server IP/joylashuvi. Faqat 80/443 port, IP bo'yicha va saytga qarab cheklangan |
| GET | `/api/v1/public/board/` | **kirishsiz**: landing uchun ko'p tekshirilganlar ro'yxati va 24 soatlik statistika (20 s keshlanadi) |
| GET | `/api/v1/health/` | docker/proksi healthcheck (baza + kesh) |
| POST | `/api/v1/bot/webhook/` | Telegram webhook (faqat Telegram uchun) |

Monitor yaratish namunasi:

```json
{
  "name": "Mening saytim",
  "url": "https://example.com/health",
  "method": "GET",
  "schedule": "*/5 * * * *",
  "timeout": 5,
  "headers": {"Authorization": "Bearer xyz"},
  "body": {}
}
```

`schedule` — oddiy 5 maydonli cron (`daqiqa soat kun oy hafta_kuni`): `* * * * *` har daqiqada,
`*/5 * * * *` har 5 daqiqada, `0 * * * *` har soatda. Eng kichik oraliq — 1 daqiqa.

Bot buyruqlari: `/start` (kod olish), `/status` (monitorlar holati), `/help`.

## Muhim qoidalar

* **DOWN mantiqi:** monitor ketma-ket `MONITOR_FAILURE_THRESHOLD` (standart 3) marta xato bergandan keyingina DOWN
  bo'ladi. Faqat holat o'zgarganda xabar yuboriladi (spam yo'q).
* **Muvaffaqiyat:** HTTP status `< 400` (redirectlar `3xx` ga ergashilmaydi, "ishlayapti" hisoblanadi).
* **SSRF himoyasi:** `localhost`, ichki tarmoq (10.x, 192.168.x, 172.16.x), `169.254.169.254` va hokazo manzillar rad etiladi. Host bir marta DNS orqali aniqlanib, so'rov aynan shu IP ga yuboriladi (DNS rebinding ishlamaydi); redirectlarga ergashilmaydi, javob tanasi o'qilmaydi (`monitors/net.py`).
* **Jadval vaqti:** cron soat/kun maydonlari `MONITOR_TIMEZONE` (standart `Asia/Tashkent`) bo'yicha hisoblanadi.
* **Reverse proxy:** `NUM_PROXIES` to'g'ri qo'yilmasa, tezlik cheklovlari (OTP, kirish, ommaviy tekshiruv) hamma foydalanuvchiga umumiy bo'lib qoladi yoki soxta `X-Forwarded-For` ga aldanadi.
* **Server joylashuvi (ixtiyoriy):** `GEOIP_CITY_DB` / `GEOIP_ASN_DB` (.mmdb). Berilmasa landing faqat IP ni ko'rsatadi.
* **Loglar** `PINGLOG_RETENTION_DAYS` (30) kundan keyin, ommaviy tekshiruvlar `PUBLICCHECK_RETENTION_DAYS` (3) kundan keyin avtomatik o'chiriladi.
* **Production:** `DEBUG=false` bo'lsa `SECRET_KEY` majburiy (kamida 32 belgi), HTTPS-redirect/HSTS/secure cookie yoqiladi. Lokal sinov uchun `CELERY_TASK_ALWAYS_EAGER=true` vazifalarni worker'siz bajaradi.

Production deploy: ildizdagi `README.md` ga qarang.

## Testlar

```bash
pip install -r requirements-dev.txt
python manage.py test
```