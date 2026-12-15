"use client";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

const reduced = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** 0 dan `to` gacha silliq sanaydi (kamaytirilgan harakat yoqilgan bo'lsa darhol ko'rsatadi). */
export function useCountUp(to: number, ms = 700) {
  const [v, setV] = useState(0);
  useEffect(() => {
    if (reduced()) { setV(to); return; }
    let raf = 0; const t0 = performance.now();
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / ms);
      setV(Math.round(to * (1 - (1 - p) ** 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [to, ms]);
  return v;
}
export const Num = ({ to, suffix = "" }: { to: number; suffix?: string }) => <>{useCountUp(to)}{suffix}</>;

/** Ekranga kirganda yumshoq paydo bo'ladi. */
export function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null), [on, setOn] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || reduced() || !("IntersectionObserver" in window)) { setOn(true); return; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setOn(true); io.disconnect(); } }, { rootMargin: "0px 0px -8% 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <div ref={ref} className={`rv ${on ? "on" : ""} ${className}`} style={{ "--d": `${delay}ms` } as CSSProperties}>{children}</div>;
}

/* ---------- Illustratsiyalar ---------- */
const C = { blue: "#229ED9", deep: "#1F76C2", pale: "#E8F4FD", line: "#C5DFF3", ok: "#4FAE4E", bad: "#D9383A", ink: "#17212B" };

/** Bo'sh ro'yxat: lupa va puls chizig'i. */
export const EmptyArt = () => (
  <svg className="art" viewBox="0 0 200 140" width="200" height="140" aria-hidden>
    <ellipse cx="100" cy="128" rx="62" ry="6" fill={C.pale} />
    <rect x="30" y="22" width="120" height="82" rx="12" fill="#fff" stroke={C.line} strokeWidth="2" />
    <rect x="42" y="34" width="34" height="8" rx="4" fill={C.pale} /><rect x="116" y="34" width="22" height="8" rx="4" fill={C.line} />
    <path className="draw" d="M42 78h20l8-18 12 34 10-24 8 8h38" fill="none" stroke={C.blue} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
    <g className="bob"><circle cx="146" cy="86" r="20" fill="#fff" stroke={C.deep} strokeWidth="4" /><path d="M161 101l16 16" stroke={C.deep} strokeWidth="6" strokeLinecap="round" /><path d="M138 86l6 6 10-12" fill="none" stroke={C.ok} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /></g>
  </svg>
);

/** Xato / oflayn: bulut va uzilgan signal. */
export const OfflineArt = () => (
  <svg className="art" viewBox="0 0 200 140" width="200" height="140" aria-hidden>
    <ellipse cx="100" cy="128" rx="58" ry="6" fill="#FDE4E1" />
    <g className="bob">
      <path d="M58 92a22 22 0 0 1 4-43 30 30 0 0 1 57-6 26 26 0 0 1 21 49z" fill="#fff" stroke="#F3C5C1" strokeWidth="2.5" strokeLinejoin="round" />
      <circle cx="100" cy="70" r="17" fill={C.bad} /><path d="M93 63l14 14M107 63L93 77" stroke="#fff" strokeWidth="4" strokeLinecap="round" />
    </g>
    <path className="blink" d="M36 60a34 34 0 0 0 0 38M26 54a46 46 0 0 0 0 50" fill="none" stroke="#F3C5C1" strokeWidth="3" strokeLinecap="round" />
    <path className="blink b2" d="M164 60a34 34 0 0 1 0 38M174 54a46 46 0 0 1 0 50" fill="none" stroke="#F3C5C1" strokeWidth="3" strokeLinecap="round" />
  </svg>
);

/** Birinchi monitor: kartalar va "+" belgisi. */
export const AddArt = () => (
  <svg className="art" viewBox="0 0 200 140" width="200" height="140" aria-hidden>
    <ellipse cx="100" cy="128" rx="62" ry="6" fill={C.pale} />
    <rect x="46" y="34" width="108" height="70" rx="12" fill="#fff" stroke={C.line} strokeWidth="2" transform="rotate(-6 100 69)" />
    <rect x="46" y="30" width="108" height="70" rx="12" fill="#fff" stroke={C.line} strokeWidth="2" />
    <circle cx="66" cy="50" r="8" fill={C.pale} /><rect x="80" y="45" width="44" height="8" rx="4" fill={C.line} /><rect x="66" y="68" width="72" height="6" rx="3" fill={C.pale} />
    <g>{[0, 1, 2, 3, 4, 5, 6, 7, 8].map(i => <rect key={i} className="bar" style={{ "--i": i } as CSSProperties} x={66 + i * 8} y="80" width="5" height="12" rx="2" fill={i === 5 ? C.bad : C.ok} />)}</g>
    <g className="bob"><circle cx="150" cy="96" r="20" fill={C.deep} /><path d="M150 87v18M141 96h18" stroke="#fff" strokeWidth="4" strokeLinecap="round" /></g>
  </svg>
);

/** Qidiruv natijasi topilmadi. */
export const NoMatchArt = () => (
  <svg className="art" viewBox="0 0 200 140" width="200" height="140" aria-hidden>
    <ellipse cx="100" cy="128" rx="54" ry="6" fill={C.pale} />
    <g className="bob"><circle cx="92" cy="62" r="36" fill="#fff" stroke={C.deep} strokeWidth="6" /><path d="M118 88l30 30" stroke={C.deep} strokeWidth="9" strokeLinecap="round" /><path d="M78 56h0M106 56h0" stroke={C.ink} strokeWidth="6" strokeLinecap="round" /><path d="M82 77q10-8 20 0" fill="none" stroke={C.ink} strokeWidth="4" strokeLinecap="round" /></g>
  </svg>
);

/** Bosh sahifa fonidagi radar: tekshiruv "hududlardan" kelayotganini bildiradi. */
export const RadarArt = () => (
  <svg className="art radar" viewBox="0 0 400 400" aria-hidden>
    <defs><radialGradient id="rg" cx="50%" cy="50%" r="50%"><stop offset="0" stopColor={C.blue} stopOpacity=".22" /><stop offset="1" stopColor={C.blue} stopOpacity="0" /></radialGradient></defs>
    <circle cx="200" cy="200" r="190" fill="url(#rg)" />
    {[60, 110, 160, 190].map(r => <circle key={r} cx="200" cy="200" r={r} fill="none" stroke={C.line} strokeWidth="1.5" strokeDasharray="3 7" />)}
    <g className="sweep"><path d="M200 200L200 10A190 190 0 0 1 335 65z" fill={C.blue} opacity=".1" /></g>
    {[[338, 88], [48, 250], [300, 340], [110, 332], [240, 28]].map(([x, y], i) => <g key={i}><circle className="blip" style={{ "--i": i } as CSSProperties} cx={x} cy={y} r="5" fill="none" stroke={C.blue} strokeWidth="2" /><circle cx={x} cy={y} r="3.5" fill={C.blue} /></g>)}
  </svg>
);

/** "Qanday ishlaydi" bosqichlari uchun kichik rasmlar. */
export const StepArt = ({ n }: { n: 1 | 2 | 3 }) => (
  <svg className="art step" viewBox="0 0 120 72" width="120" height="72" aria-hidden>
    {n === 1 && <><rect x="8" y="20" width="104" height="32" rx="16" fill="#fff" stroke={C.line} strokeWidth="2" /><rect x="22" y="33" width="46" height="6" rx="3" fill={C.line} /><circle className="blink" cx="26" cy="36" r="0" /><rect x="82" y="26" width="24" height="20" rx="10" fill={C.deep} /><path className="caret" d="M74 28v16" stroke={C.blue} strokeWidth="2.5" strokeLinecap="round" /></>}
    {n === 2 && <><circle cx="60" cy="40" r="26" fill={C.pale} /><path d="M34 40a26 26 0 0 1 52 0" fill="none" stroke={C.line} strokeWidth="6" strokeLinecap="round" /><path className="needle" d="M60 40L78 22" stroke={C.deep} strokeWidth="4" strokeLinecap="round" /><circle cx="60" cy="40" r="5" fill={C.deep} /></>}
    {n === 3 && <><circle cx="60" cy="36" r="26" fill={C.pale} /><path d="M60 62S42 46 42 34a18 18 0 0 1 36 0c0 12-18 28-18 28z" fill="#fff" stroke={C.deep} strokeWidth="3" strokeLinejoin="round" /><circle cx="60" cy="34" r="6" fill={C.ok} /></>}
  </svg>
);

/* ---------- Skeletonlar ---------- */
const S = ({ w, h = 14, r = 8, round }: { w?: number | string; h?: number; r?: number; round?: boolean }) =>
  <span className="sk" style={{ width: round ? h : w, height: h, borderRadius: round ? "50%" : r, flex: round || w ? "none" : undefined }} />;

/** Natija kartasi bilan bir xil shaklda: sakrash (layout shift) bo'lmaydi. */
export const ResultSkeleton = ({ label }: { label: string }) => (
  <div className="card res skel" role="status" aria-label={label}>
    <div className="row" style={{ flexWrap: "nowrap" }}><S round h={40} /><div style={{ flex: 1, display: "grid", gap: 8 }}><S w="46%" h={16} /><S w="28%" h={11} /></div><S w={96} h={30} r={999} /></div>
    <div className="metrics">{[0, 1, 2].map(i => <div className="m" key={i}><S round h={40} /><div style={{ display: "grid", gap: 8, flex: 1 }}><S w="50%" h={10} /><S w="70%" h={16} /></div></div>)}</div>
    <S h={50} r={8} />
  </div>
);

export const BoardSkeleton = () => (
  <div className="skel-list" role="status" aria-label="Loading">
    {[0, 1, 2, 3].map(i => <div className="skel-row" key={i}><S round h={40} /><div style={{ flex: 1, display: "grid", gap: 8 }}><S w={`${52 - i * 6}%`} h={15} /><S w="30%" h={11} /></div><S w={84} h={26} r={999} /></div>)}
  </div>
);

export const TileSkeleton = () => (
  <div className="card tile skel" aria-hidden>
    <div className="row" style={{ flexWrap: "nowrap" }}><S round h={40} /><div style={{ flex: 1, display: "grid", gap: 8 }}><S w="60%" h={16} /><S w="40%" h={11} /></div></div>
    <S h={28} r={4} /><S w="45%" h={11} />
    <div className="row between"><S w={92} h={26} r={999} /><S w={108} h={44} r={999} /></div>
  </div>
);

export const DetailSkeleton = () => (
  <div className="skel-detail" role="status" aria-label="Yuklanmoqda">
    <div className="row" style={{ flexWrap: "nowrap" }}><S round h={40} /><div style={{ flex: 1, display: "grid", gap: 8 }}><S w="34%" h={22} /><S w="52%" h={12} /></div><S w={110} h={28} r={999} /></div>
    <div className="row">{[0, 1, 2, 3].map(i => <S key={i} w={120} h={44} r={999} />)}</div>
    <div className="grid">{[0, 1, 2].map(i => <div className="card" key={i} style={{ padding: 16, display: "grid", gap: 10 }}><S w="40%" h={12} /><S w="60%" h={28} /></div>)}</div>
    <div className="card" style={{ padding: 16 }}><S h={96} r={8} /></div>
  </div>
);
