/**
 * Sayt haqidagi yagona manba: SEO, manifest, sitemap va robots shu yerdan oladi.
 * Brend nomi yoki matnlarni o'zgartirmoqchi bo'lsangiz, faqat shu faylni tahrirlang.
 */
const raw = process.env.NEXT_PUBLIC_SITE_URL?.trim();
if (!raw && process.env.NODE_ENV === "production" && typeof window === "undefined") {
  console.warn("[seo] NEXT_PUBLIC_SITE_URL belgilanmagan: canonical, sitemap va share-rasm havolalari localhost'ga ishora qiladi.");
}

export const SITE = {
  name: "UpDown",
  /** Kunlik/cron jadvallar qaysi vaqt zonasida hisoblanishi (backenddagi MONITOR_TIMEZONE bilan mos bo'lsin) */
  scheduleTz: "Toshkent (UTC+5)",
  /** Domen, oxirida "/" siz. Masalan: https://updown.uz */
  url: (raw ? (/^https?:\/\//i.test(raw) ? raw : `https://${raw}`) : "http://localhost:3000").replace(/\/+$/, ""),
  /** Ikonkadagi ko'k rang: brauzer paneli (theme-color) va PWA uchun */
  color: "#0164FA",
  title: "UpDown — Istalgan saytni bepul tekshiring",
  description: "Domen, IP manzil yoki havolani kiriting va darhol natija oling: sayt holati, javob vaqti, server joylashuvi va SSL muddati. Bepul, ro‘yxatdan o‘tmasdan.",
  descriptionEn: "Free website and IP uptime checker. Enter a domain, IP address or URL and get status, response time, server location and SSL expiry instantly. No sign-up.",
  keywords: [
    "sayt tekshirish", "sayt ishlayaptimi", "uptime monitor", "sayt monitoringi", "javob vaqti", "SSL tekshirish", "IP manzil tekshirish",
    "website uptime checker", "is website down", "site status checker", "response time", "SSL checker",
  ],
};
