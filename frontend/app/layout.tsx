import type { Metadata, Viewport } from "next";
import "@fontsource/plus-jakarta-sans/400.css";
import "@fontsource/plus-jakarta-sans/500.css";
import "@fontsource/plus-jakarta-sans/600.css";
import "@fontsource/plus-jakarta-sans/700.css";
import "@fontsource/plus-jakarta-sans/800.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/600.css";
import "@fontsource/caveat/700.css";
import "flag-icons/css/flag-icons.min.css";
import "./globals.css";
import "./polish.css";
import "./ui.css";
import { Toaster } from "sonner";
import { SITE } from "@/lib/site";

// Ikonkalar (favicon.ico, icon.png, apple-icon.png) va share-rasm (opengraph-image.png, twitter-image.png)
// app/ papkasidagi fayllardan avtomatik ulanadi; manifest, robots va sitemap ham shu papkada.
export const metadata: Metadata = {
  metadataBase: new URL(SITE.url),
  title: { default: SITE.title, template: `%s | ${SITE.name}` },
  description: SITE.description,
  applicationName: SITE.name,
  keywords: SITE.keywords,
  category: "technology",
  formatDetection: { telephone: false },
  openGraph: { type: "website", siteName: SITE.name, title: SITE.title, description: SITE.description, locale: "uz_UZ", alternateLocale: ["en_US"] },
  twitter: { card: "summary_large_image", title: SITE.title, description: SITE.description },
  robots: { index: true, follow: true, googleBot: { index: true, follow: true, "max-image-preview": "large", "max-snippet": -1 } },
  // Qidiruv tizimlarida egalikni tasdiqlash (ixtiyoriy): .env.local ga kod qo'ying
  verification: { google: process.env.GOOGLE_SITE_VERIFICATION, yandex: process.env.YANDEX_VERIFICATION },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: SITE.color };

// Qidiruv tizimlariga sayt haqida tuzilgan ma'lumot (schema.org)
const jsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    { "@type": "WebSite", "@id": `${SITE.url}/#website`, url: SITE.url, name: SITE.name, description: SITE.description, inLanguage: ["uz", "en"] },
    {
      "@type": "WebApplication", "@id": `${SITE.url}/#app`, url: SITE.url, name: SITE.name,
      description: SITE.descriptionEn, applicationCategory: "DeveloperApplication", operatingSystem: "Any", browserRequirements: "Requires JavaScript",
      inLanguage: ["uz", "en"], isAccessibleForFree: true, image: `${SITE.url}/icons/icon-512.png`,
      offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
    },
  ],
};

// Kirgan foydalanuvchi uchun bosh sahifadagi landing paydo bo'lib qolmasligi uchun (CSS: html[data-auth] .landing).
// Landing serverda chiziladi, qidiruv botlari uni to'liq ko'radi.
const authFlag = `try{if(localStorage.getItem("access"))document.documentElement.setAttribute("data-auth","1")}catch(e){}`;

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="uz" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: authFlag }} /></head>
      <body>
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }} />
        {children}
        <Toaster richColors position="bottom-center" />
      </body>
    </html>
  );
}
