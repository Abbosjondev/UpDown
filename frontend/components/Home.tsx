"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { api, loggedIn, logout, Overview, MonitorInput } from "@/lib/api";
import { Landing } from "@/components/Landing";
import { Badge, MonitorForm, ago, clock, when } from "@/components/ui";
import { Confirm, Modal } from "@/components/Modal";
import { Favicon, host, Icon } from "@/components/visual";
import { AddArt, NoMatchArt, TileSkeleton } from "@/components/art";

type Item = Overview;
type Filter = "ALL" | "UP" | "DOWN" | "PAUSED";
type Sort = "status" | "name" | "speed" | "new";
const FILTERS: [Filter, string][] = [["ALL", "Hammasi"], ["UP", "Ishlayapti"], ["DOWN", "Muammoli"], ["PAUSED", "To'xtatilgan"]];
const SORTS: [Sort, string][] = [["status", "Holat: muammolilar birinchi"], ["name", "Nomi (A–Z)"], ["speed", "Javob vaqti"], ["new", "Yangi qo'shilgan"]];
const pref = <T extends string>(k: string, def: T, ok: readonly string[]): T => { try { const v = localStorage.getItem(k); return v && ok.includes(v) ? v as T : def; } catch { return def; } };
const lastMs = (m: Item) => m.logs[0]?.response_time ?? 0;
const dayUptime = (m: Item) => m.uptime_24h != null ? Math.round(m.uptime_24h * 10) / 10 : null; // serverda hisoblangan (oxirgi 24 soat)

export function Home() {
  const [guest, setGuest] = useState(true), [items, setItems] = useState<Item[]>();
  const [modal, setModal] = useState<"add" | "logout" | { edit: Item } | { del: Item } | null>(null);
  const [query, setQuery] = useState(""), [filter, setFilter] = useState<Filter>("ALL"), [sort, setSort] = useState<Sort>("status");
  const [busy, setBusy] = useState<number[]>([]), [error, setError] = useState(""), [live, setLive] = useState(true), [updated, setUpdated] = useState("");
  const search = useRef<HTMLInputElement>(null), busyRef = useRef(false), itemsRef = useRef<Item[] | undefined>(undefined);

  const load = useCallback(async () => {
    try { const list = await api.overview(); itemsRef.current = list; setItems(list); setUpdated(clock()); setError(""); return list; }
    catch (e) { setError((e as Error).message); }
  }, []);

  useEffect(() => {
    const ok = loggedIn(); setGuest(!ok);
    if (!ok) return;
    setFilter(pref("f", "ALL", FILTERS.map(f => f[0]))); setSort(pref("s", "status", SORTS.map(s => s[0])));
    try { setLive(localStorage.getItem("live") !== "0"); } catch {}
    load();
    const expired = () => { setGuest(true); setItems(undefined); toast.error("Sessiya tugadi. Qaytadan kiring."); };
    addEventListener("session-expired", expired);
    return () => removeEventListener("session-expired", expired);
  }, [load]);

  // Jonli rejim: monitorlarni backend (Celery) o'z jadvali bo'yicha tekshiradi; bu yerda natijalar har 30 soniyada
  // yangilanadi va holat o'zgargan bo'lsa toast chiqadi
  useEffect(() => {
    if (guest || !live) return;
    const timer = setInterval(async () => {
      if (busyRef.current || document.hidden) return;
      const prev = itemsRef.current, next = await load();
      next?.forEach(m => {
        const was = prev?.find(x => x.id === m.id)?.last_status;
        if (!was || was === m.last_status || !m.is_active) return;
        if (m.last_status === "DOWN") toast.error(`${m.name} ishlamay qoldi`, { description: host(m.url) });
        else if (m.last_status === "UP" && was === "DOWN") toast.success(`${m.name} yana ishlayapti`, { description: host(m.url) });
      });
    }, 30000);
    return () => clearInterval(timer);
  }, [guest, live, load]);

  // Klaviatura: "/" — qidiruv, "n" — yangi monitor
  useEffect(() => {
    if (guest) return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.metaKey || e.ctrlKey || e.altKey || el?.closest("input, textarea, select, dialog, [contenteditable]")) return;
      if (e.key === "/") { e.preventDefault(); search.current?.focus(); }
      else if (e.key === "n") { e.preventDefault(); setModal("add"); }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [guest]);

  const pick = <T extends string>(k: string, set: (v: T) => void) => (v: T) => { set(v); try { localStorage.setItem(k, v); } catch {} };
  const toggleLive = () => { const v = !live; setLive(v); try { localStorage.setItem("live", v ? "1" : "0"); } catch {} toast(v ? "Jonli rejim yoqildi: natijalar har 30 soniyada yangilanadi" : "Jonli rejim o'chirildi"); };

  async function check(list: Item[]) {
    busyRef.current = true; setBusy(list.map(m => m.id));
    try {
      const res = await api.check(list);
      await load();
      let up = 0, down = 0;
      res.forEach(l => l.status === "UP" ? up++ : down++);
      const waiting = list.length - res.size;
      if (list.length === 1) {
        const m = list[0], log = res.get(m.id);
        if (!log) toast(`${m.name}: tekshiruv navbatga qo'yildi`, { description: "Natija birozdan so'ng chiqadi" });
        else log.status === "UP" ? toast.success(`${m.name} ishlayapti`, { description: `HTTP ${log.status_code} · ${log.response_time} ms` })
          : toast.error(`${m.name} ishlamayapti`, { description: log.status_code ? `HTTP ${log.status_code}` : "Javob yo'q" });
      } else (down ? toast.warning : toast.success)(`${res.size} ta monitor tekshirildi`, { description: [down ? `${up} ta ishlayapti, ${down} tasida muammo` : "Hammasi joyida", waiting ? `${waiting} tasining natijasi hali kelmadi` : ""].filter(Boolean).join(" · ") });
    } catch (e) { toast.error((e as Error).message); }
    busyRef.current = false; setBusy([]);
  }
  async function toggle(m: Item) {
    try { await api.update(m.id, { is_active: !m.is_active }); await load(); toast(m.is_active ? `${m.name} to'xtatildi` : `${m.name} yoqildi`, { icon: m.is_active ? "⏸" : "▶" }); }
    catch (e) { toast.error((e as Error).message); }
  }
  async function save(v: MonitorInput, edit?: Item) {
    if (edit) { await api.update(edit.id, v); toast.success("O'zgarishlar saqlandi"); }
    else { await api.create(v); toast.success(`${v.name} qo'shildi`, { description: "Birinchi tekshiruv bajarilmoqda…" }); setTimeout(load, 4000); }
    setModal(null); await load();
  }

  const counts = useMemo(() => ({
    ALL: items?.length ?? 0, UP: items?.filter(m => m.is_active && m.last_status === "UP").length ?? 0,
    DOWN: items?.filter(m => m.is_active && m.last_status === "DOWN").length ?? 0, PAUSED: items?.filter(m => !m.is_active).length ?? 0,
  }), [items]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = items?.filter(m => (filter === "ALL" || (filter === "PAUSED" ? !m.is_active : m.is_active && m.last_status === filter)) && `${m.name} ${m.url}`.toLowerCase().includes(q));
    const rank = (m: Item) => !m.is_active ? 2 : m.last_status === "DOWN" ? 0 : 1;
    return list?.sort((a, b) => sort === "name" ? a.name.localeCompare(b.name, "uz") : sort === "speed" ? lastMs(b) - lastMs(a) : sort === "new" ? b.id - a.id : rank(a) - rank(b) || a.name.localeCompare(b.name, "uz"));
  }, [items, query, filter, sort]);

  if (guest) return <Landing />;
  const filtering = query !== "" || filter !== "ALL";
  const edit = modal && typeof modal === "object" && "edit" in modal ? modal.edit : undefined;
  const del = modal && typeof modal === "object" && "del" in modal ? modal.del : undefined;
  return (
    <main>
      <header className="row between"><h1>Monitorlar</h1><div className="row">
        <button onClick={() => setModal("add")} title="Yangi monitor (N)"><Icon n="plus" />Qo'shish</button>
        <button className="ghost" disabled={!items?.length || busy.length > 0} onClick={() => check(items!.filter(m => m.is_active))}><Icon n="refresh" />Hammasini tekshirish</button>
        <button className="ghost" onClick={() => setModal("logout")}><Icon n="logout" />Chiqish</button>
      </div></header>

      <div className="toolbar">
        <div className="searchbox">
          <Icon n="search" />
          <input ref={search} type="search" aria-label="Qidirish" placeholder="Nomi yoki manzili bo'yicha qidirish" value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === "Escape") { setQuery(""); e.currentTarget.blur(); } }} />
          {!query && <kbd aria-hidden>/</kbd>}
        </div>
        <label className="sortsel"><span className="sr">Saralash</span><select value={sort} onChange={e => pick<Sort>("s", setSort)(e.target.value as Sort)}>{SORTS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      </div>
      <div className="row filters" role="group" aria-label="Filtr">
        {FILTERS.map(([k, title]) => (counts[k] > 0 || k === "ALL" || filter === k) && <button key={k} className={`fbtn ${filter === k ? "" : "ghost"} ${k === "DOWN" && counts.DOWN ? "warn" : ""}`} aria-pressed={filter === k} onClick={() => pick<Filter>("f", setFilter)(k)}>{title}<span className="cnt">{counts[k]}</span></button>)}
        <button className={`livebtn ghost ${live ? "on" : ""}`} aria-pressed={live} onClick={toggleLive} title="Jonli rejim: har 30 soniyada avtomatik tekshirish"><span className="dot" aria-hidden />Jonli{updated && <small>{updated}</small>}</button>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {!shown ? !error && <div className="tiles">{[0, 1, 2, 3].map(i => <TileSkeleton key={i} />)}</div> :
        <div className="tiles">
          {shown.map((m, i) => {
            const up = dayUptime(m), ms = lastMs(m);
            return (
              <article className={`card tile in ${m.is_active ? m.last_status : "PAUSED"} ${busy.includes(m.id) ? "scan" : ""}`} key={m.id} style={{ animationDelay: `${Math.min(i, 8) * 45}ms` }}>
                <Link href={`/monitors/${m.id}`} className="row tlink" style={{ flexWrap: "nowrap" }}><Favicon url={m.url} /><div style={{ minWidth: 0 }}><h2 className="cut" title={m.name}>{m.name}</h2><p className="mute cut" title={m.url}>{host(m.url)}</p></div></Link>
                <div className="bars mini" aria-hidden>{m.logs.slice(0, 24).reverse().map((l, k) => <i key={l.id} className={l.status} style={{ "--i": k } as React.CSSProperties} />)}</div>
                <div className="tstats">
                  <span title="Oxirgi 24 soat"><b>{up != null ? `${up}%` : "—"}</b><small>uptime</small></span>
                  <span><b>{m.is_active && ms ? `${ms} ms` : "—"}</b><small>javob</small></span>
                  <span title={m.last_checked_at ? when(m.last_checked_at) : undefined}><b><Icon n={m.is_active ? "clock" : "pause"} />{m.is_active ? ago(m.last_checked_at).replace(" oldin", "") : "pauza"}</b><small>{m.is_active ? "oxirgi tekshiruv" : "to'xtatilgan"}</small></span>
                </div>
                <div className="row between">{m.is_active ? <Badge s={m.last_status} /> : <span className="badge">To'xtatilgan</span>}<button className="ghost" disabled={busy.length > 0} onClick={() => check([m])}><Icon n="refresh" />{busy.includes(m.id) ? "Tekshirilmoqda…" : "Tekshirish"}</button></div>
                <div className="iconbtns">
                  <a className="ibtn" href={m.url} target="_blank" rel="noreferrer noopener" aria-label={`${m.name} saytini ochish`} title="Saytni ochish"><Icon n="ext" /></a>
                  <button className="ibtn" aria-label={m.is_active ? "To'xtatish" : "Yoqish"} title={m.is_active ? "To'xtatish" : "Yoqish"} onClick={() => toggle(m)}><Icon n={m.is_active ? "pause" : "play"} /></button>
                  <button className="ibtn" aria-label="Tahrirlash" title="Tahrirlash" onClick={() => setModal({ edit: m })}><Icon n="edit" /></button>
                  <span className="grow" style={{ minWidth: 0 }} />
                  <button className="ibtn bad" aria-label="O'chirish" title="O'chirish" onClick={() => setModal({ del: m })}><Icon n="trash" /></button>
                </div>
              </article>
            );
          })}
        </div>}
      {shown && !shown.length && <div className="empty">{items!.length ? <NoMatchArt /> : <AddArt />}<h3>{items!.length ? "Mos monitor topilmadi" : "Birinchi monitoringizni qo'shing"}</h3><p className="mute">{items!.length ? "Qidiruvni o'zgartiring yoki filtrni tozalang." : "Saytingiz manzilini kiriting, biz uni doimiy kuzatib boramiz."}</p>{items!.length ? <button className="ghost" onClick={() => { setQuery(""); pick<Filter>("f", setFilter)("ALL"); }}><Icon n="x" />Tozalash</button> : <button onClick={() => setModal("add")}><Icon n="plus" />Monitor qo'shish</button>}</div>}
      {items && items.length > 0 && !filtering && <p className="foothint"><kbd>/</kbd> qidirish · <kbd>N</kbd> yangi monitor</p>}

      {modal === "add" && <Modal title="Yangi monitor" onClose={() => setModal(null)}><MonitorForm onCancel={() => setModal(null)} onSave={v => save(v)} /></Modal>}
      {edit && <Modal title="Monitorni tahrirlash" onClose={() => setModal(null)}><MonitorForm initial={edit} onCancel={() => setModal(null)} onSave={v => save(v, edit)} /></Modal>}
      {del && <Confirm danger title="Monitorni o'chirish" confirm="Ha, o'chirilsin" onClose={() => setModal(null)}
        text={<><b>{del.name}</b> ({host(del.url)}) va uning barcha loglari o'chiriladi. Buni qaytarib bo'lmaydi.</>}
        onConfirm={async () => { try { await api.remove(del.id); setModal(null); await load(); toast.success(`${del.name} o'chirildi`); } catch (e) { toast.error((e as Error).message); } }} />}
      {modal === "logout" && <Confirm title="Tizimdan chiqish" confirm="Chiqish" onClose={() => setModal(null)} text="Chiqqaningizdan so'ng bosh sahifaga qaytasiz. Monitorlaringiz saqlanib qoladi: qaytib kirsangiz yana ko'rasiz."
        onConfirm={() => { logout(); setModal(null); setGuest(true); setItems(undefined); toast("Tizimdan chiqdingiz"); }} />}
    </main>
  );
}
