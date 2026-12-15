import type { Metadata } from "next";
import { Home } from "@/components/Home";

// Bosh sahifa serverda chiziladi: qidiruv botlari landingni to'liq ko'radi.
// Kirgan foydalanuvchi uchun brauzerda monitorlar paneliga almashadi (components/Home.tsx).
export const metadata: Metadata = { alternates: { canonical: "/" } };

export default function Page() {
  return <Home />;
}
