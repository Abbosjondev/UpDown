/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone", // Docker uchun minimal server (node server.js)
  poweredByHeader: false,
  skipTrailingSlashRedirect: true, // Django API manzillari "/" bilan tugaydi: Next ularni "/" siz manzilga yo'naltirib yubormasin
  reactStrictMode: true,
  // Productionda /api/* ni reverse proxy (Caddy/nginx) to'g'ridan-to'g'ri backendga yo'naltiradi.
  // Lokal ishlab chiqishda (npm run dev) so'rovlar shu yerdan Django ga proksilanadi — CORS kerak emas.
  async rewrites() {
    if (process.env.NODE_ENV === "production") return [];
    const api = process.env.API_ORIGIN || "http://127.0.0.1:8000";
    // "/" bilan tugaydigan manzillar alohida qoida: aks holda Next oxirgi "/" ni tushirib qoldiradi, Django esa uni talab qiladi.
    return ["api", "admin"].flatMap(p => [
      { source: `/${p}/:path*/`, destination: `${api}/${p}/:path*/` },
      { source: `/${p}/:path*`, destination: `${api}/${p}/:path*` },
    ]);
  },
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    }];
  },
};
export default nextConfig;
