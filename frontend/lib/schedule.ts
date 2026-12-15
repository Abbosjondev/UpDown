/**
 * Tekshiruv jadvalini (cron) qulay boshqarish uchun yordamchilar.
 * Uchta rejim: "interval" (har N daqiqada), "daily" (har kuni soat X:Y da), "cron" (o'zi yozgan ifoda).
 * UI (components/ui.tsx dagi ScheduleField) shu funksiyalarga tayanadi.
 */

export type ScheduleMode = "interval" | "daily" | "cron";

const pad = (n: number) => String(n).padStart(2, "0");
const two = (s: string) => /^\d+$/.test(s) ? +s : null;

/** `* * * * *` — 5 ta maydonga bo'linganmi va har biri asosiy cron sintaksisiga mosmi, shunchaki tekshiradi. */
const FIELD = /^(\*|\d+(-\d+)?)(\/\d+)?(,(\*|\d+(-\d+)?)(\/\d+)?)*$/;
export function isValidCron(expr: string): boolean {
  const parts = expr.trim().split(/\s+/);
  return parts.length === 5 && parts.every(p => FIELD.test(p));
}

// Cron ifodasidan interval (daqiqa) o'qiydi: N daqiqalik qadam (N 60 ning bo'luvchisi), "0 * * * *" va soatlik qadam (24 ning bo'luvchisi).
function readInterval(expr: string): number | null {
  const [mi, h, dom, mo, dow] = expr.trim().split(/\s+/);
  if (dom !== "*" || mo !== "*" || dow !== "*") return null;
  if (h === "*") {
    if (mi === "*") return 1;
    const m = /^\*\/(\d+)$/.exec(mi);
    return m && +m[1] > 0 && +m[1] < 60 && 60 % +m[1] === 0 ? +m[1] : null;
  }
  if (mi !== "0") return null;
  const hm = /^\*\/(\d+)$/.exec(h);
  return hm && +hm[1] > 1 && 24 % +hm[1] === 0 ? +hm[1] * 60 : null;
}

/** Cron ifodasidan kunlik vaqtni o'qiydi: faqat "M H * * *" (H,M — aniq sonlar) shaklini taniydi. */
function readDaily(expr: string): { h: number; m: number } | null {
  const [mi, h, dom, mo, dow] = expr.trim().split(/\s+/);
  if (dom === "*" && mo === "*" && dow === "*") {
    const hh = two(h), mm = two(mi);
    if (hh != null && mm != null && hh < 24 && mm < 60) return { h: hh, m: mm };
  }
  return null;
}

/** Berilgan cron ifodasi qaysi rejimga mos kelishini aniqlaydi (forma ochilganda boshlang'ich holat uchun). */
export function modeOf(expr: string): ScheduleMode {
  if (readInterval(expr) != null) return "interval";
  if (readDaily(expr) != null) return "daily";
  return "cron";
}
export const intervalOf = (expr: string) => readInterval(expr) ?? 5;
export const dailyOf = (expr: string) => readDaily(expr) ?? { h: 9, m: 0 };

// "120 daqiqalik qadam" cron-da har 2 soatda emas, har soatda ishlaydi; shuning uchun 60 daqiqadan oshganda soat maydonidan foydalanamiz.
export const cronFromInterval = (minutes: number) => minutes <= 1 ? "* * * * *" : minutes < 60 ? `*/${minutes} * * * *` : minutes === 60 ? "0 * * * *" : `0 */${minutes / 60} * * *`;
export const cronFromDaily = (h: number, m: number) => `${m} ${h} * * *`;

/** Interval tanlash ro'yxatidagi variantlarning o'zbekcha (kelishikli) sarlavhasi. */
export function intervalLabel(n: number): string {
  if (n === 1) return "Har daqiqada";
  if (n < 60) return `Har ${n} daqiqada`;
  if (n === 60) return "Har soatda";
  if (n % 60 === 0) return `Har ${n / 60} soatda`;
  return `Har ${Math.floor(n / 60)} soat ${n % 60} daqiqada`;
}
export const INTERVAL_OPTIONS = [1, 2, 5, 10, 15, 20, 30, 60, 120, 180, 360, 720]; // cron faqat 60 va 24 ning bo'luvchilarini aniq ifodalaydi

const WEEKDAYS = ["yakshanba", "dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba"];
const MONTHS = ["", "yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];

/** "0,30" / "1-5" / "*\/15" kabi bitta cron maydonini o'qib bo'ladigan ro'yxatga aylantiradi. */
function expand(field: string, max: number): number[] | "every" {
  if (field === "*") return "every";
  const out = new Set<number>();
  for (const part of field.split(",")) {
    const stepM = /^(\*|\d+(?:-\d+)?)\/(\d+)$/.exec(part);
    if (stepM) {
      const [, base, stepS] = stepM, step = +stepS;
      const [from, to] = base === "*" ? [0, max] : base.includes("-") ? base.split("-").map(Number) : [+base, max];
      for (let i = from; i <= to; i += step) out.add(i);
    } else if (part.includes("-")) {
      const [a, b] = part.split("-").map(Number);
      for (let i = a; i <= b; i++) out.add(i);
    } else out.add(+part);
  }
  return [...out].sort((a, b) => a - b);
}

/** Cron ifodasini o'zbekcha, inson o'qiydigan jumlaga aylantiradi. Tushunarsiz holatlarda maydonlarni alohida izohlaydi. */
export function describeCron(expr: string): string {
  const text = expr.trim();
  if (!isValidCron(text)) return "Noto'g'ri cron ifodasi: 5 ta maydon kerak (daqiqa soat kun oy hafta-kuni)";
  const [mi, h, dom, mo, dow] = text.split(/\s+/);

  const everyN = readInterval(text);
  if (everyN != null) return `${intervalLabel(everyN)} tekshiriladi`;

  const d = readDaily(text);
  if (d) return `Har kuni soat ${pad(d.h)}:${pad(d.m)} da tekshiriladi`;

  // Har soatda / har N soatda, daqiqasi belgilangan
  if (dom === "*" && mo === "*" && dow === "*") {
    const mm = two(mi), hours = expand(h, 23);
    if (mm != null && hours === "every") return mm === 0 ? "Har soatning boshida tekshiriladi" : `Har soatning ${pad(mm)}-daqiqasida tekshiriladi`;
    const stepM = /^\*\/(\d+)$/.exec(h);
    if (mm != null && stepM) return `Har ${stepM[1]} soatda bir marta (${pad(mm)}-daqiqada) tekshiriladi`;
    if (mm != null && Array.isArray(hours) && hours.length <= 6) return `Har kuni soat ${hours.map(x => `${pad(x)}:${pad(mm)}`).join(", ")} da tekshiriladi`;
  }

  // Haftaning muayyan kunlarida
  if (dom === "*" && mo === "*" && dow !== "*") {
    const days = expand(dow, 6), mm = two(mi), hh = two(h);
    if (Array.isArray(days) && days.length && mm != null && hh != null)
      return `Har hafta ${days.map(x => WEEKDAYS[x % 7]).join(", ")} kunlari soat ${pad(hh)}:${pad(mm)} da tekshiriladi`;
  }

  // Oyning muayyan kunida
  if (dom !== "*" && mo === "*" && dow === "*") {
    const dd = two(dom), mm = two(mi), hh = two(h);
    if (dd != null && mm != null && hh != null) return `Har oyning ${dd}-kunida, soat ${pad(hh)}:${pad(mm)} da tekshiriladi`;
  }

  // Umumiy holat: har bir maydonni alohida tushuntirish
  const parts: string[] = [];
  if (mi !== "*") parts.push(`${mi}-daqiqada`);
  if (h !== "*") parts.push(`soat ${h} da`);
  if (dom !== "*") parts.push(`oyning ${dom}-kunida`);
  if (mo !== "*") { const n = two(mo); parts.push(n && MONTHS[n] ? MONTHS[n] + " oyida" : `${mo}-oyda`); }
  if (dow !== "*") { const days = expand(dow, 6); parts.push(Array.isArray(days) ? `${days.map(x => WEEKDAYS[x % 7]).join(", ")} kunlari` : "hafta kunlarida"); }
  return parts.length ? `Maxsus jadval: ${parts.join(", ")}` : "Har daqiqada tekshiriladi";
}

export const CRONTAB_GURU = (expr: string) => `https://crontab.guru/#${encodeURIComponent(expr.trim().replace(/\s+/g, "_"))}`;
