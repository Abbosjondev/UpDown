"use client";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Favicon, Geo, Icon, ServerInfo, host } from "./visual";
import { Num, OfflineArt, ResultSkeleton } from "./art";
import { linkIcon } from "@/lib/draft";
import { checkSite, isCheckError, type SiteCheck } from "@/lib/public";
import { copyText } from "./ui";

type Result = SiteCheck & { geo?: Geo | null };
const RECENT = "recent-checks";
const readRecent = (): string[] => { try { return JSON.parse(localStorage.getItem(RECENT) || "[]").filter((x: unknown) => typeof x === "string").slice(0, 5); } catch { return []; } };
const writeRecent = (l: string[]) => { try { localStorage.setItem(RECENT, JSON.stringify(l)); } catch {} };

const EXAMPLES = [["github.com", "globe"], ["wikipedia.org", "globe"], ["8.8.8.8", "server"]] as const;
const tone = (ms: number) => ms < 400 ? "good" : ms < 1200 ? "warn" : "bad";
const sslTone = (d: number) => d < 14 ? "bad" : d < 30 ? "warn" : "good";

export function QuickCheck({ lang = "uz" }: { lang?: "en" | "uz" }) {
  const [url, setUrl] = useState(""), [r, setResult] = useState<Result>();
  const [error, setError] = useState(""), [busy, setBusy] = useState(false), [step, setStep] = useState(0), [recent, setRecent] = useState<string[]>([]);
  const card = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null);
  const t = (en: string, uz: string) => lang === "en" ? en : uz;
  const idle = !r && !busy && !error;
  const steps = [t("Resolving address…", "Manzil aniqlanmoqda…"), t("Connecting to server…", "Serverga ulanilmoqda…"), t("Waiting for a response…", "Javob kutilmoqda…")];

  // Tekshiruv paytida bosqichlar almashib turadi: foydalanuvchi jarayon davom etayotganini ko'radi
  useEffect(() => {
    if (!busy) return;
    setStep(0);
    const id = setInterval(() => setStep(s => Math.min(s + 1, 2)), 1100);
    return () => clearInterval(id);
  }, [busy]);
  // Oxirgi tekshiruvlar va ?q=example.com havolasi (ulashilgan natija)
  useEffect(() => {
    setRecent(readRecent());
    const q = new URLSearchParams(location.search).get("q");
    if (q) run(q);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  // Natija chiqqach, ko'rinish maydoniga silliq olib keladi
  useEffect(() => { if (r || error) card.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [r, error]);

  async function run(target: string) {
    if (!target.trim()) return;
    setUrl(target); setBusy(true); setError(""); setResult(undefined);
    const data = await checkSite(target.trim());
    if (isCheckError(data)) {
      setError(({
        blocked: t("Private and internal addresses can’t be checked.", "Ichki tarmoq manzillarini tekshirib bo‘lmaydi."),
        invalid: t("Enter a domain, an IP address or a full URL.", "Domen, IP manzil yoki to‘liq URL kiriting."),
        rate: t("Too many checks. Please wait a minute and try again.", "Tekshiruvlar juda ko‘p. Bir daqiqa kutib, qayta urinib ko‘ring."),
        network: t("Can’t reach the server. Check your connection and try again.", "Serverga ulanib bo‘lmadi. Internetni tekshirib, qayta urinib ko‘ring."),
        server: t("Something went wrong on our side. Please try again shortly.", "Bizning tomonda xatolik. Birozdan so‘ng qayta urinib ko‘ring."),
      })[data.error]);
      toast.error(t("Check failed", "Tekshiruv bajarilmadi"));
      setBusy(false); return;
    }
    setResult(data);
    const host0 = host(data.url); // ommaviy ro'yxatga faqat bosh sahifa tushadi — buni server o'zi hal qiladi
    const next = [target.trim(), ...readRecent().filter(x => x !== target.trim())].slice(0, 5);
    writeRecent(next); setRecent(next);
    toast[data.up ? "success" : "error"](data.up ? t(`${host0} is online · ${data.ms} ms`, `${host0} ishlayapti · ${data.ms} ms`) : t(`${host0} is offline`, `${host0} ishlamayapti`));
    dispatchEvent(new Event("checked"));
    setBusy(false);
  }
  async function share(x: Result) {
    const ok = await copyText(`${location.origin}/?q=${encodeURIComponent(host(x.url))}`);
    toast[ok ? "success" : "error"](ok ? t("Link copied", "Havola nusxalandi") : t("Couldn’t copy", "Nusxalab bo‘lmadi"));
  }
  async function copy(x: Result) {
    const text = `${host(x.url)} — ${x.up ? "online" : "offline"}${x.code ? ` · HTTP ${x.code}` : ""} · ${x.ms} ms${x.sslDays != null ? ` · SSL ${x.sslDays}d` : ""}`;
    const ok = await copyText(text);
    toast[ok ? "success" : "error"](ok ? t("Result copied", "Natija nusxalandi") : t("Couldn’t copy", "Nusxalab bo‘lmadi"));
  }

  return (
    <div className="qc">
      <form className={`sb ${busy ? "busy" : ""}`} onSubmit={e => { e.preventDefault(); run(url); }} aria-busy={busy}>
        <span style={{ display: "flex" }} dangerouslySetInnerHTML={{ __html: linkIcon }} />
        <input ref={input} className="sbi" required disabled={busy} aria-label={t("Website address", "Sayt manzili")} placeholder={t("example.com, 8.8.8.8 or a full URL", "example.com, 8.8.8.8 yoki to‘liq URL")} inputMode="url" autoCapitalize="off" autoCorrect="off" spellCheck={false} value={url} onChange={e => { setUrl(e.target.value); if (error) setError(""); }} />
        {url && !busy && <button type="button" className="clear" aria-label={t("Clear", "Tozalash")} onClick={() => { setUrl(""); setResult(undefined); setError(""); input.current?.focus(); }}><Icon n="x" /></button>}
        <button className="btn" disabled={busy}>{busy ? <span className="spin" aria-hidden /> : <Icon n="search" />}{busy ? t("Checking", "Tekshirilmoqda") : t("Check", "Tekshirish")}</button>
      </form>

      <div className="out" aria-live="polite" ref={card}>
        {idle && <div className="ex"><span>{t("Try:", "Misol:")}</span>{EXAMPLES.map(([x, icon]) => <button key={x} type="button" className="chip" onClick={() => run(x)}><Icon n={icon} />{x}</button>)}</div>}
        {idle && recent.length > 0 && <div className="ex recent"><span>{t("Recent:", "Oxirgilari:")}</span>{recent.map(x => <button key={x} type="button" className="chip" onClick={() => run(x)}><Icon n="clock" />{x.replace(/^https?:\/\//, "")}</button>)}<button type="button" className="chip ghostchip" onClick={() => { writeRecent([]); setRecent([]); toast(t("History cleared", "Tarix tozalandi")); }}><Icon n="trash" />{t("Clear", "Tozalash")}</button></div>}

        {busy && <>
          <ResultSkeleton label={t("Checking", "Tekshirilmoqda")} />
          <p className="progress" key={step}><span className="pdot" aria-hidden />{steps[step]}</p>
        </>}

        {error && <div className="card res bad empty-state" role="alert">
          <OfflineArt />
          <h3>{t("We couldn’t run that check", "Tekshiruv bajarilmadi")}</h3>
          <p>{error}</p>
          <div className="ex"><span>{t("Try:", "Misol:")}</span>{EXAMPLES.map(([x, icon]) => <button key={x} type="button" className="chip" onClick={() => run(x)}><Icon n={icon} />{x}</button>)}</div>
        </div>}

        {r && <div className={`card res ${r.up ? "good" : "bad"} result`}>
          <div className="rhead">
            <Favicon url={r.url} />
            <div className="grow" style={{ minWidth: 0 }}>
              <h3 className="verdict cut" title={r.url}>{host(r.url)}</h3>
              <p className="cut" title={r.url}>{r.up ? t("is up and responding", "ishlayapti va javob beryapti") : r.code ? t(`responded with an error (HTTP ${r.code})`, `xato qaytardi (HTTP ${r.code})`) : t("didn’t respond", "javob bermadi")}</p>
            </div>
            <span className={`badge big ${r.up ? "UP" : "DOWN"}`}><Icon n={r.up ? "ok" : "fail"} />{r.up ? t("Online", "Onlayn") : t("Offline", "Oflayn")}</span>
          </div>

          <div className="metrics">
            <div className="m" style={{ "--i": 0 } as React.CSSProperties}><Icon n="hash" /><div><small>{t("Status code", "Holat kodi")}</small><b>{r.code ?? "—"}</b></div></div>
            <div className={`m t-${tone(r.ms)}`} style={{ "--i": 1 } as React.CSSProperties}><Icon n="gauge" /><div><small>{t("Response", "Javob vaqti")}</small><b><Num to={r.ms} /> ms</b></div></div>
            <div className={`m ${r.sslDays != null ? `t-${sslTone(r.sslDays)}` : ""}`} style={{ "--i": 2 } as React.CSSProperties}><Icon n={r.sslDays != null && r.sslDays < 14 ? "shieldAlert" : "shield"} /><div><small>{t("SSL valid", "SSL muddati")}</small><b>{r.sslDays != null ? `${r.sslDays} ${t("days", "kun")}` : "—"}</b></div></div>
          </div>

          {r.ip && <ServerInfo ip={r.ip} geo={r.geo} lang={lang} label={t("Server", "Server")} />}
          {!r.up && !r.code && <p className="hintbox"><Icon n="pulse" />{t("The site may be down for everyone, or blocked from our server only. Try again in a minute.", "Sayt hamma uchun ishlamayotgan yoki faqat bizning serverimizdan ko‘rinmayotgan bo‘lishi mumkin. Bir daqiqadan so‘ng qayta urinib ko‘ring.")}</p>}

          <div className="actions">
            <button type="button" className="btn o" onClick={() => run(url)}><Icon n="refresh" />{t("Check again", "Qayta tekshirish")}</button>
            <button type="button" className="btn o" onClick={() => copy(r)}><Icon n="copy" />{t("Copy result", "Nusxalash")}</button>
            <button type="button" className="btn o" onClick={() => share(r)}><Icon n="link" />{t("Copy link", "Havolani nusxalash")}</button>
          </div>
        </div>}
      </div>
    </div>
  );
}
