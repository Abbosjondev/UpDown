import type { MetadataRoute } from "next";
import { SITE } from "@/lib/site";

// Ommaga ochiq sahifa bitta: bosh sahifa. Qolganlari (kirish, monitorlar) indekslanmaydi.
export default function sitemap(): MetadataRoute.Sitemap {
  return [{ url: SITE.url, changeFrequency: "daily", priority: 1 }];
}
