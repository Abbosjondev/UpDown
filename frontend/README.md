# UpDown — frontend (Next.js)

Backend (Django REST) bilan bevosita ishlaydi. Barcha so'rovlar **bir xil origin**dagi `/api/v1/*` ga ketadi,
shuning uchun CORS kerak emas.

## Lokal ishlab chiqish

```bash
cp .env.example .env.local        # NEXT_PUBLIC_TELEGRAM_BOT ni to'ldiring
npm install && npm run dev        # http://localhost:3000
```

`npm run dev` da `/api/*` va `/admin/*` so'rovlari `next.config.mjs` orqali Django ga (`API_ORIGIN`, standart
`http://127.0.0.1:8000`) proksilanadi. Backendni `../backend/README.md` bo'yicha ishga tushiring.
Kirish: Telegram bot kodi yoki (admin uchun) login/parol.

## Tuzilma

- `lib/http.ts` — fetch qatlami: JWT, `401` da tokenni avtomatik yangilash, xatolarni o'zbekchaga o'girish.
- `lib/api.ts` — monitorlar va kirish. `api.check()` tekshiruvni navbatga qo'yib, yangi log chiqquncha kutadi.
- `lib/public.ts` — landing: tezkor tekshiruv (`/public/check/`) va ommaviy ro'yxat (`/public/board/`).
- `lib/schedule.ts` — interval/kunlik/cron tahriri. Kunlik/cron vaqt `SITE.scheduleTz` (Toshkent) bo'yicha, bu
  backenddagi `MONITOR_TIMEZONE` bilan mos bo'lishi kerak.

## Production

`NEXT_PUBLIC_*` qiymatlar **build vaqtida** kodga joylanadi (o'zgarsa, qayta build). Docker bilan joylash:
ildizdagi `README.md`.
