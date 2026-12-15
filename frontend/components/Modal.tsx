"use client";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Icon } from "./visual";

/**
 * Modal oyna: brauzerning o'zining <dialog> elementi (fokus oyna ichida qoladi, Esc yopadi, orqa fon bosilmaydi).
 * Chaqiruvchi uni shartli chizadi: `{open && <Modal …/>}`.
 */
export function Modal({ title, onClose, children, size = "md", locked = false }: { title: string; onClose: () => void; children: ReactNode; size?: "sm" | "md" | "lg"; locked?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null), id = useId(), down = useRef(false);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    return () => { if (d?.open) d.close(); };
  }, []);
  return (
    <dialog ref={ref} className={`modal ${size}`} aria-labelledby={id}
      onCancel={e => { e.preventDefault(); if (!locked) onClose(); }}
      onMouseDown={e => { down.current = e.target === ref.current; }}
      onClick={e => { if (down.current && e.target === ref.current && !locked) onClose(); }}>
      <div className="mhead">
        <h2 id={id}>{title}</h2>
        <button type="button" className="mx" aria-label="Yopish" disabled={locked} onClick={onClose}><Icon n="x" /></button>
      </div>
      <div className="mbody">{children}</div>
    </dialog>
  );
}

/** Tasdiqlash oynasi (o'chirish, chiqish va h.k.). onConfirm xato tashlasa, oyna ochiq qoladi va xato ko'rsatiladi. */
export function Confirm({ title, text, confirm, danger, onConfirm, onClose }: { title: string; text: ReactNode; confirm: string; danger?: boolean; onConfirm: () => Promise<unknown> | unknown; onClose: () => void }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  async function go() {
    setBusy(true); setError("");
    try { await onConfirm(); } catch (e) { setError((e as Error).message); setBusy(false); }
  }
  return (
    <Modal title={title} size="sm" onClose={onClose} locked={busy}>
      <p className="mtext">{text}</p>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="mfoot">
        <button type="button" className="ghost" disabled={busy} onClick={onClose}>Bekor qilish</button>
        <button type="button" className={danger ? "dangerfill" : ""} autoFocus disabled={busy} onClick={go}>{busy ? "Bajarilmoqda…" : confirm}</button>
      </div>
    </Modal>
  );
}
