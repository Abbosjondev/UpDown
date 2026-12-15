/**
 * Foydalanuvchi kiritgan matnni tekshiriladigan manzilga aylantiradi (brauzerda, serversiz).
 * Qabul qilinadi: example.com, example.com/check/ping, https://example.com/a?b=1, 8.8.8.8, 2606:4700::1111.
 * Qaytadi: Target — yaroqli; "blocked" — ichki tarmoq yoki port; null — yaroqsiz.
 */
export type Target = { url: URL; host: string; isIp: boolean; hasScheme: boolean };

const SCHEME = /^[a-z][a-z0-9+.-]*:\/\//i;
const V4 = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/;
const DOMAIN = /^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$/i;

export const bareHost = (hostname: string) => hostname.replace(/^\[|\]$/g, "");
export const isIpHost = (h: string) => V4.test(h) || (h.includes(":") && /^[0-9a-f:.]+$/i.test(h));

function privateV4(h: string) {
  const m = V4.exec(h); if (!m) return false;
  const [a, b] = [+m[1], +m[2]];
  return a === 0 || a === 10 || a === 127 || a >= 224 || (a === 100 && b >= 64 && b < 128) || (a === 169 && b === 254) ||
    (a === 172 && b >= 16 && b < 32) || (a === 192 && b === 168) || (a === 198 && (b === 18 || b === 19));
}

export function parseTarget(input: unknown): Target | "blocked" | null {
  if (typeof input !== "string") return null;
  const raw = input.trim();
  if (!raw || raw.length > 2048 || /\s/.test(raw)) return null;
  const hasScheme = SCHEME.test(raw);
  let text = raw;
  if (!hasScheme) {
    const head = raw.split(/[/?#]/)[0];
    text = `https://${head.includes(":") && !head.includes("]") && head.split(":").length > 2 ? `[${head}]${raw.slice(head.length)}` : raw}`;
  }
  try {
    const url = new URL(text);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    const host = bareHost(url.hostname).toLowerCase();
    url.username = ""; url.password = ""; url.hash = "";
    const ip = isIpHost(host);
    if (!ip && (host === "localhost" || /\.(localhost|local|internal)$/.test(host))) return "blocked";
    if (!ip && !DOMAIN.test(host)) return null;
    if (url.port || privateV4(host) || host === "::1" || /^(fc|fd|fe80)/i.test(host)) return "blocked";
    return { url, host, isIp: ip, hasScheme };
  } catch { return null; }
}
