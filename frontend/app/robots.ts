import type { MetadataRoute } from "next";
import { SITE } from "@/lib/site";

// /login va /monitors/* noindex meta bilan yopilgan: ularni robots.txt bilan ham yopsak, bot meta'ni o'qiy olmaydi.
export default function robots(): MetadataRoute.Robots {
  return {
    rules: [{ userAgent: "*", allow: "/" }],
    sitemap: `${SITE.url}/sitemap.xml`,
  };
}
