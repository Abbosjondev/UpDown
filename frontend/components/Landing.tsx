"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { docsUrl, gh, rest } from "@/lib/draft";
import { SITE } from "@/lib/site";
import { PublicBoard, Stats } from "./PublicBoard";
import { QuickCheck } from "./QuickCheck";
import { Icon, Telegram } from "./visual";
import { RadarArt, Reveal, StepArt } from "./art";

export type Lang = "en" | "uz";
export const T = ({ en, uz }: { en: string; uz: string }) => <><span className="en">{en}</span><span className="uz">{uz}</span></>;

export function Landing() {
  // Serverda chiqadigan (qidiruv botlari ko'radigan) til: sahifa va meta'lar bilan bir xil, o'zbekcha
  const [lang, setLang] = useState<Lang>("uz");
  useEffect(() => {
    const saved = localStorage.getItem("lang");
    setLang(saved === "en" || saved === "uz" ? saved : navigator.language.toLowerCase().startsWith("en") ? "en" : "uz");
  }, []);
  const pick = (l: Lang) => { setLang(l); localStorage.setItem("lang", l); };
  return (
    <div className="landing" data-lang={lang} lang={lang}>
      <header style={{ borderBottom: "1px solid #E4EAF0" }}>
        <div className="w row between" style={{ minHeight: 68, padding: "0 24px" }}>
          <Link href="/" className="row" style={{ fontWeight: 700, fontSize: 20, gap: 10 }}><img className="brandmark" src="/logo-mark.png" width={36} height={36} alt="" /><span className="brandname">{SITE.name}</span></Link>
          <nav className="nv">
            <a className="nl" href="#stats"><T en="Statistics" uz="Statistika" /></a><a className="nl" href="#faq"><T en="FAQ" uz="Savollar" /></a>{docsUrl && <a className="nl" href={docsUrl} target="_blank" rel="noreferrer noopener"><T en="Docs" uz="Hujjatlar" /></a>}
            <div className="lang" role="group" aria-label="Language">{(["uz", "en"] as const).map(l => <button key={l} aria-pressed={lang === l} onClick={() => pick(l)}>{l.toUpperCase()}</button>)}</div>
            <Link href="/login" className="btn lg"><Telegram size={18} /><T en="Login" uz="Kirish" /></Link>
          </nav>
        </div>
      </header>
      <section className="screen" id="top">
        <div className="hero-bg" aria-hidden><RadarArt />
          <span className="float f1"><Icon n="ok" />200 OK</span><span className="float f2"><Icon n="gauge" />142 ms</span><span className="float f3"><Icon n="lock" />SSL · 62 <T en="days" uz="kun" /></span><span className="float f4"><Icon n="pin" />Frankfurt</span>
        </div>
        <div className="intro">
          <div style={{ marginBottom: 24 }} dangerouslySetInnerHTML={{ __html: gh }} />
          <h1 className="hl">
            <T en="Check any website " uz="Istalgan saytni " /><span className="fr"><T en="for free" uz="bepul" /></span><span className="uz"> tekshiring</span>
          </h1>
          <p className="sub"><T en="Enter a domain, an IP address or a full link and get an instant answer: status, response time, server location and SSL." uz="Domen, IP manzil yoki to‘liq havolani kiriting va darhol javob oling: holat, javob vaqti, server joylashuvi va SSL." /></p>
        </div>
        <QuickCheck lang={lang} />
        <div className="foot">
          <ul className="feat">
            <li><Icon n="check" /><T en="Status" uz="Holat" /></li>
            <li><Icon n="bolt" /><T en="Response time" uz="Javob vaqti" /></li>
            <li><Icon n="pin" /><T en="Server location" uz="Server joylashuvi" /></li>
            <li><Icon n="lock" /><T en="SSL" uz="SSL" /></li>
          </ul>
          <a className="down" href="#board"><T en="Popular checks" uz="Ommabop tekshiruvlar" /><svg className="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg></a>
        </div>
      </section>
      <Reveal><div style={{ padding: "0 16px" }}><PublicBoard lang={lang} /></div></Reveal>
      <Reveal><Stats lang={lang} /></Reveal>
      <Reveal><section className="how" aria-labelledby="how-t">
        <h2 id="how-t" className="t"><T en="How it works" uz="Qanday ishlaydi" /></h2>
        <ol>
          {([
            [1, "search", <T key="a" en="Enter an address" uz="Manzilni kiriting" />, <T key="b" en="A domain, an IP or a full link: no sign-up needed." uz="Domen, IP yoki to‘liq havola: ro‘yxatdan o‘tish shart emas." />],
            [2, "gauge", <T key="c" en="We check it live" uz="Jonli tekshiramiz" />, <T key="d" en="Status code, response time and SSL, measured right now." uz="Holat kodi, javob vaqti va SSL aynan hozir o‘lchanadi." />],
            [3, "pin", <T key="e" en="See where it runs" uz="Qayerda ishlashini ko‘ring" />, <T key="f" en="The server’s country, city and IP, with a flag." uz="Serverning davlati, shahri va IP si, bayroq bilan." />],
          ] as const).map(([n, icon, title, text]) => (
            <li key={n}><StepArt n={n} /><span className="sn"><Icon n={icon} /></span><h3>{title}</h3><p>{text}</p></li>
          ))}
        </ol>
      </section></Reveal>
      <div dangerouslySetInnerHTML={{ __html: rest }} />
    </div>
  );
}
