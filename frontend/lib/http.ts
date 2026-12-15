/** Backend (Django) bilan umumiy HTTP qatlami: JWT, tokenni avtomatik yangilash, xatolarni o'zbekchaga o'girish. */
export const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message: string, public status = 0) { super(message); }
}

const store = {
  get: (k: string) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k: string, v: string) => { try { localStorage.setItem(k, v); } catch {} },
  del: (k: string) => { try { localStorage.removeItem(k); } catch {} },
};

export const loggedIn = () => !!store.get("access");
export function saveTokens(access: string, refresh?: string) {
  store.set("access", access); if (refresh) store.set("refresh", refresh);
  document.documentElement.setAttribute("data-auth", "1"); // landing yashiriladi (layout.tsx dagi skript bilan bir xil belgi)
}
export function logout() {
  store.del("access"); store.del("refresh");
  document.documentElement.removeAttribute("data-auth");
}
function expire(): never {
  logout();
  dispatchEvent(new Event("session-expired"));
  throw new ApiError("Sessiya tugadi. Qaytadan kiring.", 401);
}

const FIELDS: Record<string, string> = { name: "Nomi", url: "Sayt manzili", method: "So'rov turi", schedule: "Jadval", timeout: "Kutish vaqti", headers: "Headers", body: "Body", code: "Kod" };
const EN: [RegExp, string][] = [
  [/may not be (blank|null)|is required/i, "To'ldirilishi shart."],
  [/valid integer|a valid number/i, "Son kiriting."],
  [/not a valid choice/i, "Noto'g'ri qiymat tanlangan."],
  [/no active account/i, "Login yoki parol noto'g'ri."],
  [/token.*(invalid|expired)/i, "Sessiya tugadi. Qaytadan kiring."],
];
const tr = (t: string) => EN.find(([re]) => re.test(t))?.[1] ?? t;

function firstMessage(data: unknown): string {
  if (typeof data === "string") return tr(data);
  if (Array.isArray(data)) return data.length ? firstMessage(data[0]) : "";
  if (data && typeof data === "object") {
    const d = data as Record<string, unknown>;
    if (typeof d.error === "string") return tr(d.error);
    if (typeof d.detail === "string") return tr(d.detail);
    for (const [k, v] of Object.entries(d)) {
      const m = firstMessage(v);
      if (m) return FIELDS[k] ? `${FIELDS[k]}: ${m}` : m;
    }
  }
  return "";
}
function messageOf(status: number, data: unknown) {
  if (status === 429) return "So'rovlar juda ko'p. Biroz kutib, qayta urinib ko'ring.";
  if (status >= 500) return "Serverda xatolik. Birozdan so'ng qayta urinib ko'ring.";
  return firstMessage(data) || (status === 404 ? "Topilmadi." : `Xatolik (${status})`);
}

let refreshing: Promise<"ok" | "invalid" | "error"> | null = null;
function refreshTokens() {
  refreshing ??= (async () => {
    const refresh = store.get("refresh");
    if (!refresh) return "invalid" as const;
    try {
      const res = await fetch(`${BASE}/auth/token/refresh/`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh }) });
      if (res.status === 400 || res.status === 401) return "invalid" as const;
      if (!res.ok) return "error" as const;
      const d = await res.json(); saveTokens(d.access, d.refresh); return "ok" as const;
    } catch { return "error" as const; } // tarmoq uzilishi sessiyani tugatmasin
  })().finally(() => { refreshing = null; });
  return refreshing;
}

export async function call<T>(path: string, opt: { method?: string; body?: unknown; auth?: boolean } = {}): Promise<T> {
  const { method = "GET", body, auth = true } = opt;
  const send = () => fetch(`${BASE}${path}`, {
    method, cache: "no-store",
    headers: { ...(body !== undefined ? { "Content-Type": "application/json" } : {}), ...(auth && store.get("access") ? { Authorization: `Bearer ${store.get("access")}` } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  let res: Response;
  try {
    res = await send();
    if (res.status === 401 && auth) {
      const r = await refreshTokens();
      if (r === "invalid") expire();
      if (r === "error") throw new TypeError("network");
      res = await send();
      if (res.status === 401) expire();
    }
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError("Serverga ulanib bo'lmadi. Internetni tekshirib, qayta urinib ko'ring.");
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(messageOf(res.status, data), res.status);
  return data as T;
}
