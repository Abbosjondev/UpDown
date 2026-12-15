/** Monitorlar va kirish: haqiqiy backend (Django REST) bilan ishlaydi. */
import { ApiError, call, logout, loggedIn, saveTokens } from "./http";
export { ApiError, logout, loggedIn };

export type Status = "PENDING" | "UP" | "DOWN";
export type MonitorInput = { name: string; url: string; method: string; schedule: string; timeout: number; is_active: boolean; headers: unknown; body: unknown };
export type Monitor = MonitorInput & { id: number; last_status: Status; consecutive_failures: number; last_checked_at: string | null; created_at: string };
export type Log = { id: number; status: Status; status_code: number; response_time: number; checked_at: string };
export type Overview = Monitor & { logs: Log[]; uptime_24h: number | null };
export type Stats = { uptime: number; avg_response_time: number; total_checks: number };

type RawLog = { id: number; status?: string; status_code: number | null; response_time_ms: number | null; created_at: string };
type Page<T> = { count: number; results: T[] };
type Session = { access: string; refresh: string };

const toLog = (r: RawLog): Log => ({
  id: r.id, status: (r.status ?? (r.status_code != null && r.status_code < 400 ? "UP" : "DOWN")) as Status,
  status_code: r.status_code ?? 0, response_time: r.response_time_ms ?? 0, checked_at: r.created_at,
});
const clean = (v: Partial<MonitorInput>) => ({ ...v, ...("headers" in v ? { headers: v.headers ?? {} } : {}), ...("body" in v ? { body: v.body ?? {} } : {}) });
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

async function signIn(path: string, body: unknown) {
  const s = await call<Session>(path, { method: "POST", body, auth: false });
  saveTokens(s.access, s.refresh);
}
async function latest(ids: number[]) {
  if (ids.length === 1) return new Map([[ids[0], (await api.logs(ids[0], 1))[0]]]);
  return new Map((await api.overview()).filter(m => ids.includes(m.id)).map(m => [m.id, m.logs[0]]));
}

export const api = {
  otp: (code: string) => signIn("/auth/telegram-otp/", { code }),
  password: (username: string, password: string) => signIn("/auth/token/", { username, password }),
  overview: () => call<(Omit<Overview, "logs"> & { logs: RawLog[] })[]>("/monitors/overview/").then(l => l.map(m => ({ ...m, logs: m.logs.map(toLog) }))),
  get: (id: number) => call<Monitor>(`/monitors/${id}/`),
  logs: (id: number, size = 1500) => call<Page<RawLog>>(`/monitors/${id}/logs/?page_size=${size}`).then(p => p.results.map(toLog)),
  create: (v: MonitorInput) => call<Monitor>("/monitors/", { method: "POST", body: clean(v) }),
  update: (id: number, v: Partial<MonitorInput>) => call<Monitor>(`/monitors/${id}/`, { method: "PATCH", body: clean(v) }),
  remove: (id: number) => call<null>(`/monitors/${id}/`, { method: "DELETE" }),
  /**
   * Tekshiruvni navbatga qo'yadi (Celery bajaradi) va yangi log paydo bo'lguncha kutadi.
   * Qaytadi: monitor id → yangi log. Vaqt tugasa, o'sha monitor xaritada bo'lmaydi.
   */
  check: async (list: Pick<Monitor, "id">[]) => {
    const ids = list.map(m => m.id), found = new Map<number, Log>();
    const before = await latest(ids);
    await Promise.all(ids.map(id => call(`/monitors/${id}/check-now/`, { method: "POST" })));
    const end = Date.now() + 35000;
    for (let i = 0; Date.now() < end && found.size < ids.length; i++) {
      await sleep(i < 2 ? 800 : 1500);
      (await latest(ids.filter(id => !found.has(id)))).forEach((l, id) => { if (l && l.id !== before.get(id)?.id) found.set(id, l); });
    }
    return found;
  },
};

export const statsOf = (logs: Log[]): Stats => {
  const up = logs.filter(x => x.status === "UP");
  return { total_checks: logs.length, uptime: logs.length ? +(up.length / logs.length * 100).toFixed(1) : 0, avg_response_time: up.length ? Math.round(up.reduce((s, x) => s + x.response_time, 0) / up.length) : 0 };
};

export type Incident = { start: number; end: number | null; checks: number };
/** Ketma-ket DOWN loglardan hodisalar (eng yangisi birinchi). `logs` — yangisi birinchi tartibda. end=null — hozir ham davom etmoqda. */
export function incidentsOf(logs: Log[]): Incident[] {
  const out: Incident[] = []; let cur: Incident | null = null;
  for (const l of [...logs].reverse()) {
    const t = Date.parse(l.checked_at);
    if (l.status === "DOWN") { if (!cur) { cur = { start: t, end: null, checks: 0 }; out.push(cur); } cur.checks++; }
    else if (cur) { cur.end = t; cur = null; }
  }
  return out.reverse();
}
