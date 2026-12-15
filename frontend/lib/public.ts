/** Landing (kirishsiz): tezkor tekshiruv va ommaviy ro'yxat. Hammasi backenddagi /api/v1/public/* orqali. */
import { BASE } from "./http";
import { parseTarget } from "./target";

export type Geo = { cc?: string | null; city?: string | null; org?: string | null };
export type SiteCheck = { up: boolean; code: number | null; ms: number; url: string; sslDays?: number | null; ip: string | null; geo: Geo | null };
export type CheckError = { error: "invalid" | "blocked" | "rate" | "network" | "server" };
export const isCheckError = (x: SiteCheck | CheckError): x is CheckError => "error" in x;

export async function checkSite(input: string): Promise<SiteCheck | CheckError> {
  const t = parseTarget(input);
  if (!t) return { error: "invalid" };
  if (t === "blocked") return { error: "blocked" };
  try {
    const res = await fetch(`${BASE}/public/check/`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ target: t.url.href }) });
    if (res.status === 429) return { error: "rate" };
    if (res.status === 400) { const d = await res.json().catch(() => ({})); return { error: d.error === "blocked" ? "blocked" : "invalid" }; }
    if (!res.ok) return { error: "server" };
    return await res.json();
  } catch { return { error: "network" }; }
}

export type Check = { at: number; up: boolean; code: number | null; ms: number };
export type Server = { ip: string; cc?: string | null; city?: string | null; org?: string | null };
export type BoardSite = { host: string; downSince: number | null; server: Server | null; count: number; history: Check[] };
export type Board = { list: BoardSite[]; stats: { checks: number; sites: number; uptime: number | null; ms: number | null; down: number } };

let inflight: Promise<Board> | null = null, last: { at: number; data: Board } | null = null;
/** Ro'yxat va statistika bitta so'rov bilan olinadi (ikkala komponent ham chaqirsa ham). */
export function fetchBoard(force = false): Promise<Board> {
  if (!force && last && Date.now() - last.at < 5000) return Promise.resolve(last.data);
  inflight ??= fetch(`${BASE}/public/board/`, { cache: "no-store" })
    .then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json() as Promise<Board>; })
    .then(data => { last = { at: Date.now(), data }; return data; })
    .finally(() => { inflight = null; });
  return inflight;
}
