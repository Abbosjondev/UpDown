"use client";
import { useState } from "react";
import { Activity, ArrowLeft, CalendarClock, Check, ChevronDown, CircleCheck, CircleX, Clock, Copy, CopyPlus, Download, ExternalLink, Gauge, Globe, Hash, Link2, Lock, LogOut, MapPin, Pause, Pencil, Play, Plus, Radio, RefreshCw, Repeat, RotateCcw, Search, Server, ShieldAlert, ShieldCheck, Terminal, Trash2, TriangleAlert, X, Zap } from "lucide-react";

const P = {
  server: Server, check: Check, x: X, globe: Globe, bolt: Zap, refresh: RefreshCw, plus: Plus, search: Search, pin: MapPin, logout: LogOut,
  hash: Hash, gauge: Gauge, clock: Clock, pulse: Activity, lock: Lock, shield: ShieldCheck, shieldAlert: ShieldAlert,
  ok: CircleCheck, fail: CircleX, copy: Copy, back: ArrowLeft, chev: ChevronDown, pause: Pause, play: Play, edit: Pencil, trash: Trash2,
  ext: ExternalLink, download: Download, dup: CopyPlus, reset: RotateCcw, live: Radio, alert: TriangleAlert, link: Link2,
  repeat: Repeat, calClock: CalendarClock, terminal: Terminal,
};
export const Icon = ({ n }: { n: keyof typeof P }) => { const C = P[n]; return <C className="i" aria-hidden />; };

export const host = (u: string) => { try { return new URL(/^https?:/i.test(u) ? u : `https://${u}`).hostname.replace(/^\[|\]$/g, ""); } catch { return u; } };
const isIp = (h: string) => /^\d{1,3}(\.\d{1,3}){3}$/.test(h) || h.includes(":");

/**
 * Sayt ikonasi. Tartib: saytning o'z /favicon.ico si → Google xizmati → lucide Globe.
 * Google ikona topilmasa xato bermay, o'zining 16px globus rasmini qaytaradi; shuning uchun
 * uning kichik (<32px) javobi "topilmadi" deb hisoblanadi.
 */
export function Favicon({ url }: { url: string }) {
  const h = host(url), [st, setSt] = useState({ h: "", i: 0 });
  const i = st.h === h ? st.i : 0;
  const sources = [`https://${h}/favicon.ico`, `https://www.google.com/s2/favicons?domain=${encodeURIComponent(h)}&sz=64`];
  const next = () => setSt({ h, i: i + 1 });
  const fallback = isIp(h) || i >= sources.length;
  const hue = fallback ? 210 : [...h].reduce((s, c) => s + c.charCodeAt(0) * 7, 0) % 360;
  return (
    <span className="fav" style={{ background: `hsl(${hue} 80% 92%)`, color: `hsl(${hue} 60% 30%)` }} aria-hidden>
      {fallback
        ? <Globe className="i" />
        : <img key={sources[i]} src={sources[i]} alt="" referrerPolicy="no-referrer" onError={next}
            onLoad={e => { const w = e.currentTarget.naturalWidth; if (w === 0 || (i === 1 && w < 32)) next(); }} />}
    </span>
  );
}

type Lang = "en" | "uz";
export type Geo = { cc?: string | null; city?: string | null; org?: string | null };

export function countryName(cc: string, lang: Lang) {
  try { return new Intl.DisplayNames([lang], { type: "region" }).of(cc.toUpperCase()) ?? cc; } catch { return cc; }
}

/** Davlat bayrog'i: `flag-icons` paketidagi SVG lar loyiha bilan birga keladi (tashqi xizmat kerak emas). */
export function Flag({ cc, name }: { cc: string; name: string }) {
  return <span className={`fi fi-${cc.toLowerCase()} flag`} role="img" aria-label={name} title={name} />;
}

/** "Server: 🇩🇪 Germany, Frankfurt · 142.250.1.1" */
export function ServerInfo({ ip, geo, lang, label }: { ip: string; geo?: Geo | null; lang: Lang; label: string }) {
  const place = geo?.cc ? [countryName(geo.cc, lang), geo.city].filter(Boolean).join(", ") : "";
  return (
    <div className="srv">
      <Icon n="pin" />
      <small>{label}</small>
      {geo?.cc && <Flag cc={geo.cc} name={countryName(geo.cc, lang)} />}
      {place && <b>{place}</b>}
      <code title={geo?.org ?? undefined}>{ip}</code>
      {geo?.org && <span className="org cut">{geo.org}</span>}
    </div>
  );
}

/** Telegram (qog'oz samolyot) belgisi. Rangi matn rangidan olinadi. */
export const Telegram = ({ size = 20 }: { size?: number }) => (
  <svg viewBox="2 4 20 16" width={size * 1.25} height={size} fill="currentColor" aria-hidden focusable="false" style={{ flex: "none" }}>
    <path d="M16.906 7.224c.1-.002.321.023.465.14a.506.506 0 0 1 .171.325c.016.093.036.306.02.472-.18 1.898-.962 6.502-1.36 8.627-.168.9-.499 1.201-.82 1.23-.696.065-1.225-.46-1.9-.902-1.056-.693-1.653-1.124-2.678-1.8-1.185-.78-.417-1.21.258-1.91.177-.184 3.247-2.977 3.307-3.23.007-.032.014-.15-.056-.212s-.174-.041-.249-.024c-.106.024-1.793 1.14-5.061 3.345-.48.33-.913.49-1.302.48-.428-.008-1.252-.241-1.865-.44-.752-.245-1.349-.374-1.297-.789.027-.216.325-.437.893-.663 3.498-1.524 5.83-2.529 6.998-3.014 3.332-1.386 4.025-1.627 4.476-1.635z" />
  </svg>
);
