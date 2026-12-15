"use client";
import { SITE } from "@/lib/site";
import { useState } from "react";
import { MonitorInput, Status } from "@/lib/api";
import { CRONTAB_GURU, INTERVAL_OPTIONS, ScheduleMode, cronFromDaily, cronFromInterval, dailyOf, describeCron, intervalLabel, intervalOf, isValidCron, modeOf } from "@/lib/schedule";
import { Icon, host as hostOf } from "./visual";

export const Badge = ({ s }: { s: Status }) => (
  <span className={`badge ${s}`}><Icon n={s === "UP" ? "ok" : s === "DOWN" ? "fail" : "clock"} />{s === "UP" ? "Ishlayapti" : s === "DOWN" ? "Ishlamayapti" : "Kutilmoqda"}</span>
);
export const ago = (d: string | number | null) => {
  if (d == null) return "hali tekshirilmagan";
  const min = Math.floor((Date.now() - (typeof d === "number" ? d : Date.parse(d))) / 60000);
  if (min < 1) return "hozirgina";
  if (min < 60) return `${min} daqiqa oldin`;
  const h = Math.floor(min / 60);
  return h < 24 ? `${h} soat oldin` : `${Math.floor(h / 24)} kun oldin`;
};
export const when = (d: string | number | null) => d != null ? new Date(d).toLocaleString("uz-UZ", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "hali tekshirilmagan";
export const clock = (d = new Date()) => d.toLocaleTimeString("uz-UZ", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
export const duration = (ms: number) => {
  const m = Math.max(1, Math.round(ms / 60000));
  if (m < 60) return `${m} daqiqa`;
  const h = Math.floor(m / 60), r = m % 60;
  return h < 24 ? `${h} soat${r ? ` ${r} daqiqa` : ""}` : `${Math.floor(h / 24)} kun ${h % 24} soat`;
};
export const copyText = async (text: string) => { try { await navigator.clipboard.writeText(text); return true; } catch { return false; } };

const QUICK = ["github.com", "google.com", "wikipedia.org", "telegram.org"];
const withScheme = (u: string) => /^https?:\/\//i.test(u.trim()) ? u.trim() : `https://${u.trim()}`;
const niceName = (u: string) => { const h = hostOf(withScheme(u)).replace(/^www\./, "").split(".")[0] || ""; return h ? h[0].toUpperCase() + h.slice(1) : ""; };

const pad2 = (n: number) => String(n).padStart(2, "0");
const MODES: [ScheduleMode, string, "repeat" | "calClock" | "terminal"][] = [
  ["interval", "Oraliq", "repeat"], ["daily", "Kunlik", "calClock"], ["cron", "Cron", "terminal"],
];

/**
 * Tekshiruv jadvalini tanlash: "Oraliq" (har N daqiqada), "Kunlik" (har kuni belgilangan soatda)
 * yoki "Cron" (o'zi yozgan ifoda, crontab.guru havolasi bilan). Tagida har doim oddiy tilda tushuntirish ko'rsatiladi.
 */
function ScheduleField({ value, onChange }: { value: string; onChange: (cron: string) => void }) {
  const [mode, setMode] = useState<ScheduleMode>(() => modeOf(value));
  const [minutes, setMinutes] = useState(() => intervalOf(value));
  const [time, setTime] = useState(() => dailyOf(value));
  const [cronText, setCronText] = useState(value);

  function choose(m: ScheduleMode) {
    setMode(m);
    if (m === "interval") onChange(cronFromInterval(minutes));
    else if (m === "daily") onChange(cronFromDaily(time.h, time.m));
    else { setCronText(value); onChange(value); }
  }
  const changeMinutes = (n: number) => { setMinutes(n); onChange(cronFromInterval(n)); };
  const changeTime = (h: number, m: number) => { setTime({ h, m }); onChange(cronFromDaily(h, m)); };
  const changeCron = (t: string) => { setCronText(t); onChange(t); };

  const cronOk = mode !== "cron" || isValidCron(cronText);
  return (
    <div className="schedfield">
      <span className="flabel">Qanchalik tez-tez tekshirilsin?</span>
      <div className="seg" role="group" aria-label="Tekshiruv jadvali turi">
        {MODES.map(([m, title, icon]) => (
          <button type="button" key={m} aria-pressed={mode === m} onClick={() => choose(m)}><Icon n={icon} />{title}</button>
        ))}
      </div>

      {mode === "interval" && (
        <select aria-label="Har necha daqiqada" value={minutes} onChange={e => changeMinutes(+e.target.value)}>
          {INTERVAL_OPTIONS.map(n => <option key={n} value={n}>{intervalLabel(n)}</option>)}
        </select>
      )}
      {mode === "daily" && (
        <input type="time" aria-label="Kunlik tekshiruv vaqti" required value={`${pad2(time.h)}:${pad2(time.m)}`}
          onChange={e => { const [h, m] = e.target.value.split(":").map(Number); if (!Number.isNaN(h) && !Number.isNaN(m)) changeTime(h, m); }} />
      )}
      {mode === "cron" && (
        <>
          <input className="mono" aria-label="Cron ifodasi" aria-invalid={!cronOk} value={cronText} onChange={e => changeCron(e.target.value)}
            maxLength={60} spellCheck={false} autoCapitalize="off" autoCorrect="off" placeholder="*/10 * * * *" />
          <a className="gurulink" href={CRONTAB_GURU(cronText || "* * * * *")} target="_blank" rel="noreferrer noopener">
            <Icon n="ext" />crontab.guru'da tekshirib ko'rish
          </a>
        </>
      )}
      <p className={`field-hint schedhint ${cronOk ? "" : "bad"}`}>➜ {describeCron(mode === "cron" ? cronText : value)}</p>
      {mode !== "interval" && <p className="field-hint">Vaqt {SITE.scheduleTz} bo'yicha hisoblanadi.</p>}
    </div>
  );
}

/** Monitor qo'shish / tahrirlash formasi (modal ichida ishlatiladi). */
const filled = (x: unknown) => x != null && typeof x === "object" && Object.keys(x).length > 0; // backend bo'sh headers/body ni {} deb qaytaradi
export function MonitorForm({ initial, submitLabel, onSave, onCancel }: { initial?: MonitorInput; submitLabel?: string; onSave: (v: MonitorInput) => Promise<unknown>; onCancel: () => void }) {
  const [v, set] = useState({
    name: initial?.name ?? "", url: initial?.url ?? "", method: initial?.method ?? "GET",
    schedule: initial?.schedule ?? "*/5 * * * *", timeout: initial?.timeout ?? 10, is_active: initial?.is_active ?? true,
    headers: filled(initial?.headers) ? JSON.stringify(initial?.headers) : "", body: filled(initial?.body) ? JSON.stringify(initial?.body) : "",
  });
  const [error, setError] = useState(""), [busy, setBusy] = useState(false), [named, setNamed] = useState(!!initial);
  const field = (k: "name" | "headers" | "body", title: string, props: object = {}) =>
    <label>{title}<input value={v[k]} onChange={e => { set({ ...v, [k]: e.target.value }); if (k === "name") setNamed(true); }} {...props} /></label>;
  const setUrl = (url: string) => set(s => ({ ...s, url, name: named ? s.name : niceName(url) }));

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError("");
    if (!isValidCron(v.schedule)) return setError("Tekshiruv jadvali noto'g'ri: cron ifodasini tekshiring");
    let headers, body;
    try { headers = JSON.parse(v.headers || "{}"); body = v.body ? JSON.parse(v.body) : {}; }
    catch { return setError("Headers yoki Body — noto'g'ri JSON"); }
    const url = withScheme(v.url);
    try { const u = new URL(url); if (!u.hostname.includes(".") && !/^\[|^localhost$/.test(u.hostname)) throw 0; } catch { return setError("Sayt manzili noto'g'ri. Masalan: example.com"); }
    setBusy(true);
    try { await onSave({ ...v, name: v.name.trim() || niceName(url), url, headers, body }); } catch (x) { setError((x as Error).message); setBusy(false); }
  }
  return (
    <form className="mform grid" onSubmit={submit}>
      <label>Sayt manzili
        <input value={v.url} onChange={e => setUrl(e.target.value)} required maxLength={200} type="text" inputMode="url" autoCapitalize="off" spellCheck={false} autoFocus={!initial} placeholder="example.com yoki https://example.com/health" />
      </label>
      {!initial && <div className="quick" aria-label="Tezkor tanlash"><span>Tezkor:</span>{QUICK.map(q => <button type="button" key={q} className="chip" onClick={() => setUrl(q)}>{q}</button>)}</div>}
      {field("name", "Nomi", { required: true, maxLength: 50, placeholder: "Masalan: Mening saytim" })}
      <ScheduleField value={v.schedule} onChange={schedule => set({ ...v, schedule })} />
      <details className="adv">
        <summary>Qo'shimcha sozlamalar</summary>
        <div className="grid">
          <label>So'rov turi (metod)<select value={v.method} onChange={e => set({ ...v, method: e.target.value })}>{["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"].map(m => <option key={m}>{m}</option>)}</select></label>
          <label>Kutish vaqti (soniya)<input type="number" min={1} max={60} value={v.timeout} onChange={e => set({ ...v, timeout: +e.target.value })} /></label>
          {field("headers", "Headers (JSON)")}
          {field("body", "Body (JSON)")}
        </div>
      </details>
      <label className="row check"><input type="checkbox" checked={v.is_active} onChange={e => set({ ...v, is_active: e.target.checked })} />Faol (monitoring yoqilgan)</label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="mfoot"><button type="button" className="ghost" onClick={onCancel} disabled={busy}>Bekor qilish</button><button disabled={busy}>{busy ? "Saqlanmoqda…" : submitLabel ?? (initial ? "Saqlash" : "Qo'shish")}</button></div>
    </form>
  );
}
