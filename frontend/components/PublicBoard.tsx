"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { checkSite, fetchBoard, isCheckError, type Board } from "@/lib/public";
import { Favicon, Icon, ServerInfo } from "./visual";
import { EmptyArt, BoardSkeleton, Num } from "./art";

type Data = Board;

function useBoard() {
  const [data, setData] = useState<Data>();
  useEffect(() => {
    let alive = true;
    const empty: Board = { list: [], stats: { checks: 0, sites: 0, uptime: null, ms: null, down: 0 } };
    const load = (force = false) => fetchBoard(force).then(d => alive && setData(d)).catch(() => alive && setData(prev => prev ?? empty));
    load();
    const timer = setInterval(() => load(), 30000), onChecked = () => load(true);
    addEventListener("checked", onChecked);
    return () => { alive = false; clearInterval(timer); removeEventListener("checked", onChecked); };
  }, []);
  return data;
}

export function Stats({ lang }: { lang: "en" | "uz" }) {
  const s = useBoard()?.stats;
  const t = (en: string, uz: string) => lang === "en" ? en : uz;
  const cards = [
    ["refresh", t("Checks", "Tekshiruvlar"), s && <Num to={s.checks} />],
    ["globe", t("Websites", "Saytlar"), s && <Num to={s.sites} />],
    ["ok", t("Successful", "Muvaffaqiyatli"), s && (s.uptime != null ? <Num to={s.uptime} suffix="%" /> : "—")],
    ["gauge", t("Avg. response", "O‘rtacha javob"), s && (s.ms != null ? <Num to={s.ms} suffix=" ms" /> : "—")],
    ["fail", t("Offline now", "Hozir oflayn"), s && <Num to={s.down} />],
  ] as const;
  return (
    <section id="stats" className="stats">
      <h2 className="t">{t("Statistics", "Statistika")}</h2>
      <p>{t("Last 24 hours, from checks made on this page.", "Oxirgi 24 soat, shu sahifadagi tekshiruvlar bo‘yicha.")}</p>
      <dl>{cards.map(([icon, title, value], i) => <div key={icon} className={`st-${icon}`} style={{ "--i": i } as React.CSSProperties}><dt><Icon n={icon} />{title}</dt><dd>{value ?? <span className="sk" style={{ width: 64, height: 26 }} />}</dd></div>)}</dl>
    </section>
  );
}

export function PublicBoard({ lang }: { lang: "en" | "uz" }) {
  const data = useBoard(), [busy, setBusy] = useState("");
  const t = (en: string, uz: string) => lang === "en" ? en : uz;
  const ago = (at: number) => {
    const min = Math.floor((Date.now() - at) / 60000);
    if (min < 1) return t("just now", "hozirgina");
    if (min < 60) return t(`${min} min ago`, `${min} daqiqa oldin`);
    const h = Math.floor(min / 60);
    return h < 24 ? t(`${h} h ago`, `${h} soat oldin`) : t(`${Math.floor(h / 24)} d ago`, `${Math.floor(h / 24)} kun oldin`);
  };
  const exact = (at: number) => { const d = new Date(at), p = (n: number) => String(n).padStart(2, "0"); return `${p(d.getDate())}.${p(d.getMonth() + 1)} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; };
  async function recheck(host: string) {
    setBusy(host);
    const r = await checkSite(host);
    if (!isCheckError(r)) { toast[r.up ? "success" : "error"](`${host}: ${r.up ? `${r.ms} ms` : t("offline", "oflayn")}`); }
    dispatchEvent(new Event("checked")); setBusy("");
  }
  const list = data?.list;
  return (
    <section className="board" id="board">
      <h2>{t("Popular and recent checks", "Ko‘p va yaqinda tekshirilganlar")}</h2>
      <p className="hint">{t("Tap a site to see its history.", "Tarixini ko‘rish uchun saytni bosing.")}</p>
      {!list ? <BoardSkeleton /> : !list.length ? <div className="none"><EmptyArt /><p>{t("No checks yet. Be the first.", "Hali tekshiruv yo‘q. Birinchi bo‘ling.")}</p><a className="btn" href="#top" onClick={e => { e.preventDefault(); scrollTo({ top: 0, behavior: "smooth" }); document.querySelector<HTMLInputElement>(".sbi")?.focus({ preventScroll: true }); }}><Icon n="search" />{t("Check a website", "Saytni tekshirish")}</a></div> :
        list.map((s, idx) => {
          const c = s.history[0];
          return (
            <details key={s.host} className="in" style={{ animationDelay: `${idx * 40}ms` }}>
              <summary>
                <Favicon url={s.host} />
                <span className="info"><b className="cut" title={s.host}>{s.host}</b><small className="cut">{ago(c.at)} · {s.count} {t(s.count === 1 ? "check" : "checks", "marta")}</small></span>
                <span className="dots" aria-hidden>{[...s.history].reverse().map(h => <i key={h.at} className={h.up ? "" : "off"} />)}</span>
                <span className="ms">{c.code ? `${c.ms} ms` : "—"}</span>
                <span className={`badge ${c.up ? "UP" : "DOWN"}`}><Icon n={c.up ? "ok" : "fail"} />{c.up ? t("Online", "Onlayn") : t("Offline", "Oflayn")}</span>
                <Icon n="chev" />
              </summary>
              <div className="more">
                {s.server && <ServerInfo ip={s.server.ip} geo={s.server} lang={lang} label={t("Server", "Server")} />}
                {s.downSince && <p className="down">{t("Offline since", "Ishlamayapti:")} {exact(s.downSince)} ({ago(s.downSince)})</p>}
                {s.history.map(h => <p key={h.at}><span>{exact(h.at)}</span><span>{h.code ? `HTTP ${h.code} · ${h.ms} ms` : t("No response", "Javob yo‘q")}</span><span className={h.up ? "ok" : "down"}>{h.up ? "●" : "✕"}</span></p>)}
                <button className="btn" disabled={!!busy} onClick={() => recheck(s.host)}><Icon n="refresh" />{busy === s.host ? t("Checking…", "Tekshirilmoqda…") : t("Check again", "Qayta tekshirish")}</button>
              </div>
            </details>
          );
        })}
    </section>
  );
}
