"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { SITE } from "@/lib/site";
import "./login.css";

const BOT = process.env.NEXT_PUBLIC_TELEGRAM_BOT; // bot username, @ belgisisiz

export default function Login() {
  const router = useRouter();
  const [otp, setOtp] = useState(true), [code, setCode] = useState("");
  const [user, setUser] = useState(""), [pass, setPass] = useState("");
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);

  async function signIn(action: () => Promise<void>) {
    setBusy(true); setError("");
    try { await action(); toast.success("Xush kelibsiz!"); router.push("/"); }
    catch (x) { setError((x as Error).message); setCode(""); setBusy(false); }
  }
  function type(value: string) {
    const next = value.replace(/\D/g, "").slice(0, 6);
    setCode(next); setError("");
    if (next.length === 6 && !busy) signIn(() => api.otp(next)); // tugmasiz, avtomatik
  }

  return (
    <div className="sign">
      <Link href="/" className="sign-back"><ArrowLeft aria-hidden />Bosh sahifa</Link>
      <div className="sign-box">
        <img className="sign-logo" src="/icons/icon-192.png" width={76} height={76} alt={SITE.name} />
        <h1>{otp ? "Kodni kiriting" : "Tizimga kirish"}</h1>
        {otp ? <>
          <p className="sign-lead">
            {BOT ? <><a href={`https://t.me/${BOT}`} target="_blank" rel="noreferrer noopener">@{BOT}</a>{" "}Telegram botiga</> : "Telegram botimizga"}{" "}
            kiring va bir martalik kodingizni oling (10 daqiqa amal qiladi).
          </p>
          <label className={`sign-otp ${error ? "bad" : ""}`}>
            <input autoFocus key={busy ? "off" : "on"} disabled={busy} value={code} onChange={e => type(e.target.value)} inputMode="numeric" autoComplete="one-time-code" aria-label="6 xonali kod" />
            {Array.from({ length: 6 }, (_, i) => <span key={i} aria-hidden className={i === Math.min(code.length, 5) ? "cur" : ""}>{code[i]}</span>)}
          </label>
        </> :
          <form className="sign-form" onSubmit={e => { e.preventDefault(); signIn(() => api.password(user, pass)); }}>
            <label>Login<input required autoComplete="username" value={user} onChange={e => setUser(e.target.value)} /></label>
            <label>Parol<input required type="password" autoComplete="current-password" value={pass} onChange={e => setPass(e.target.value)} /></label>
            <button disabled={busy}>Kirish</button>
          </form>}
        <div className="sign-status" aria-live="polite">
          {busy && <span className="sign-spin" role="status" aria-label="Tekshirilmoqda" />}
          {error && <p className="sign-error" role="alert">{error}</p>}
        </div>
        <button className="sign-alt" onClick={() => { setOtp(!otp); setCode(""); setError(""); }}>{otp ? "Parol bilan kirish" : "Telegram kod bilan kirish"}</button>
      </div>
    </div>
  );
}
