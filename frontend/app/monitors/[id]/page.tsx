"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { api, incidentsOf, loggedIn, statsOf, Log, Monitor } from "@/lib/api";
import { Favicon, Icon, host } from "@/components/visual";
import { Badge, MonitorForm, copyText, duration, when } from "@/components/ui";
import { Confirm, Modal } from "@/components/Modal";
import { DetailSkeleton } from "@/components/art";

const RANGES = [["1h", "1 soat", 36e5], ["6h", "6 soat", 6 * 36e5], ["24h", "24 soat", 864e5], ["all", "Hammasi", Infinity]] as const;
type Range = typeof RANGES[number][0];

export default function Detail() {
  const id = Number(useParams().id), router = useRouter();
  const [data, setData] = useState<{ m: Monitor; logs: Log[] }>();
  const [modal, setModal] = useState<"edit" | "copy" | "delete" | null>(null);
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [range, setRange] = useState<Range>("24h"), [onlyFails, setOnlyFails] = useState(false), [shown, setShown] = useState(15), [hover, setHover] = useState<number | null>(null);
  const load = useCallback(async () => {
    const [m, logs] = await Promise.all([api.get(id), api.logs(id)]);
    setData({ m, logs });
  }, [id]);
  useEffect(() => {
    if (!loggedIn()) { router.replace("/login"); return; }
    load().catch(e => setError(e.message));
    const expired = () => router.replace("/login");
    addEventListener("session-expired", expired);
    return () => removeEventListener("session-expired", expired);
  }, [load, router]);
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); try { await fn(); } catch (e) { toast.error((e as Error).message); } setBusy(false); };

  const view = useMemo(() => {
    if (!data) return null;
    const span = RANGES.find(r => r[0] === range)![2], now = Date.now();
    const logs = data.logs.filter(l => now - Date.parse(l.checked_at) <= span);
    const ms = logs.filter(l => l.status === "UP").map(l => l.response_time);
    return { logs, stats: statsOf(logs), min: ms.length ? Math.min(...ms) : 0, max: ms.length ? Math.max(...ms) : 0, incidents: incidentsOf(data.logs) };
  }, [data, range]);

  if (!data || !view) return <main><Link href="/" className="backlink"><Icon n="back" />Orqaga</Link>{error ? <div className="empty"><h3>Monitor topilmadi</h3><p className="error" role="alert">{error}</p><Link href="/" className="btn">Monitorlarga qaytish</Link></div> : <DetailSkeleton />}</main>;
  const { m } = data, { logs, stats: s } = view, chart = logs.slice(0, 60).reverse(), cmax = Math.max(1, ...chart.filter(l => l.status === "UP").map(l => l.response_time));
  const list = logs.filter(l => !onlyFails || l.status === "DOWN"), hv = hover != null ? chart[hover] : null;

  function exportCsv() {
    const rows = [["vaqt", "holat", "kod", "javob_ms"], ...logs.map(l => [l.checked_at, l.status, String(l.status_code), String(l.response_time)])];
    const url = URL.createObjectURL(new Blob([rows.map(r => r.join(",")).join("\n")], { type: "text/csv" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${host(m.url)}-loglar.csv` });
    a.click(); URL.revokeObjectURL(url);
    toast.success(`${logs.length} ta log yuklab olindi`);
  }

  return (
    <main>
      <Link href="/" className="backlink"><Icon n="back" />Orqaga</Link>
      <header className="row between"><Favicon url={m.url} /><div className="grow"><h1>{m.name}</h1><p className="mute cut" title={m.url}>{m.method} {m.url}</p></div>{m.is_active ? <Badge s={m.last_status} /> : <span className="badge">To'xtatilgan</span>}</header>
      <div className="row">
        <button className="lime" disabled={busy} onClick={() => run(async () => {
          const l = (await api.check([m])).get(m.id); await load();
          if (!l) toast("Tekshiruv navbatga qo'yildi", { description: "Natija birozdan so'ng chiqadi" });
          else l.status === "UP" ? toast.success("Ishlayapti", { description: `HTTP ${l.status_code} · ${l.response_time} ms` }) : toast.error("Ishlamayapti", { description: l.status_code ? `HTTP ${l.status_code}` : "Javob yo'q" });
        })}><Icon n="refresh" />{busy ? "Tekshirilmoqda…" : "Hozir tekshirish"}</button>
        <button className="ghost" disabled={busy} onClick={() => run(async () => { await api.update(id, { is_active: !m.is_active }); await load(); toast(m.is_active ? "Monitor to'xtatildi" : "Monitor yoqildi"); })}><Icon n={m.is_active ? "pause" : "play"} />{m.is_active ? "To'xtatish" : "Yoqish"}</button>
        <button className="ghost" onClick={() => setModal("edit")}><Icon n="edit" />Tahrirlash</button>
        <button className="ghost" disabled={busy} onClick={() => setModal("copy")}><Icon n="dup" />Nusxa</button>
        <button className="ghost" onClick={async () => toast[await copyText(m.url) ? "success" : "error"]("Manzil nusxalandi")}><Icon n="copy" />Manzil</button>
        <a className="ghost abtn" href={m.url} target="_blank" rel="noreferrer noopener"><Icon n="ext" />Ochish</a>
        <button className="danger" disabled={busy} onClick={() => setModal("delete")}><Icon n="trash" />O'chirish</button>
      </div>

      <div className="tabs" role="tablist" aria-label="Davr">
        {RANGES.map(([k, title]) => <button key={k} role="tab" aria-selected={range === k} className={range === k ? "" : "ghost"} onClick={() => { setRange(k); setShown(15); setHover(null); }}>{title}</button>)}
      </div>
      <section className="grid">
        <div className="card"><p className="mute">Uptime</p><p className={`num ${s.uptime < 99 ? "t-warn" : ""} ${s.uptime < 90 ? "t-bad" : ""}`}>{logs.length ? `${s.uptime}%` : "—"}</p></div>
        <div className="card"><p className="mute">O'rtacha javob</p><p className="num">{s.avg_response_time ? `${s.avg_response_time} ms` : "—"}</p>{view.max > 0 && <p className="mute">min {view.min} · max {view.max} ms</p>}</div>
        <div className="card"><p className="mute">Tekshiruvlar</p><p className="num">{s.total_checks}</p></div>
        <div className="card"><p className="mute">Hodisalar</p><p className="num">{view.incidents.length}</p></div>
      </section>

      <section className="card">
        <div className="row between"><h2>Javob vaqti</h2><p className="mute readout" aria-live="polite">{hv ? <>{when(hv.checked_at)} · <b>{hv.status === "UP" ? `${hv.response_time} ms` : "xato"}</b></> : `Oxirgi ${chart.length} ta tekshiruv`}</p></div>
        {chart.length ? <div className="bars" onMouseLeave={() => setHover(null)}>{chart.map((l, k) => <i key={l.id} tabIndex={0} aria-label={`${when(l.checked_at)}: ${l.response_time} ms`} className={`${l.status} ${hover === k ? "hv" : ""}`} onMouseEnter={() => setHover(k)} onFocus={() => setHover(k)} onBlur={() => setHover(null)} style={{ "--i": k, height: l.status === "DOWN" ? "100%" : `${Math.max(6, l.response_time / cmax * 100)}%` } as React.CSSProperties} />)}</div> : <p className="mute">Bu davrda tekshiruv yo'q.</p>}
      </section>

      <section className="card">
        <h2>Hodisalar</h2>
        {!view.incidents.length ? <p className="mute okline"><Icon n="ok" />Hech qanday uzilish bo'lmagan.</p> : view.incidents.slice(0, 6).map(i => (
          <div className="incident" key={i.start}>
            <span className={`dotl ${i.end ? "" : "live"}`} aria-hidden />
            <div className="grow"><b>{i.end ? "Uzilish" : "Hozir ishlamayapti"}</b><p className="mute">{when(i.start)}{i.end ? ` → ${when(i.end)}` : ""}</p></div>
            <span className="badge DOWN">{duration((i.end ?? Date.now()) - i.start)}</span>
          </div>))}
      </section>

      <section className="card">
        <div className="row between"><h2>Loglar</h2><div className="row">
          <button className={onlyFails ? "" : "ghost"} aria-pressed={onlyFails} onClick={() => setOnlyFails(!onlyFails)}>Faqat xatolar</button>
          <button className="ghost" disabled={!logs.length} onClick={exportCsv}><Icon n="download" />CSV</button>
        </div></div>
        {!list.length && <p className="mute">{logs.length ? "Xato yo'q." : "Hali log yo'q."}</p>}
        {list.slice(0, shown).map(l => <div className="row between logrow" key={l.id}><span className="mute">{when(l.checked_at)}</span><span>{l.status_code || "—"} · {l.response_time} ms</span><Badge s={l.status} /></div>)}
        {!onlyFails && range === "all" && data.logs.length >= 1500 && <p className="mute">Oxirgi 1500 ta tekshiruv ko'rsatilmoqda.</p>}
        {list.length > shown && <button className="ghost more" onClick={() => setShown(shown + 20)}>Yana ko'rsatish ({list.length - shown})</button>}
      </section>

      {modal === "edit" && <Modal title="Monitorni tahrirlash" onClose={() => setModal(null)}><MonitorForm initial={m} onCancel={() => setModal(null)} onSave={async v => { await api.update(id, v); setModal(null); await load(); toast.success("O'zgarishlar saqlandi"); }} /></Modal>}
      {modal === "copy" && <Modal title="Monitor nusxasi" onClose={() => setModal(null)}><MonitorForm initial={{ ...m, name: `${m.name} (nusxa)` }} submitLabel="Qo'shish" onCancel={() => setModal(null)} onSave={async v => { const c = await api.create(v); setModal(null); toast.success("Nusxa yaratildi", { action: { label: "Ochish", onClick: () => router.push(`/monitors/${c.id}`) } }); }} /></Modal>}
      {modal === "delete" && <Confirm danger title="Monitorni o'chirish" confirm="Ha, o'chirilsin" onClose={() => setModal(null)}
        text={<><b>{m.name}</b> va uning barcha loglari o'chiriladi. Buni qaytarib bo'lmaydi.</>}
        onConfirm={async () => { await api.remove(id); toast.success(`${m.name} o'chirildi`); router.push("/"); }} />}
    </main>
  );
}
