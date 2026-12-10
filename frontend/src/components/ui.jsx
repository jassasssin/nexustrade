import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { CheckCircle2, AlertTriangle, Info, X } from "lucide-react";
import { colorFor, initials } from "../format";

/* ── toasts ─────────────────────────────────────────────── */
const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((type, title, msg) => {
    const id = Math.random().toString(36).slice(2);
    setItems((l) => [...l.slice(-3), { id, type, title, msg }]);
    setTimeout(() => setItems((l) => l.filter((t) => t.id !== id)), 4600);
  }, []);
  const Icon = { success: CheckCircle2, error: AlertTriangle, info: Info };
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" data-testid="toast-stack">
        {items.map((t) => {
          const I = Icon[t.type] || Info;
          return (
            <div key={t.id} className={`toast ${t.type}`} data-testid="toast" role="status">
              <div className="ticon"><I size={17} /></div>
              <div><b>{t.title}</b>{t.msg && <span>{t.msg}</span>}</div>
            </div>
          );
        })}
      </div>
    </ToastCtx.Provider>
  );
}

/* ── modal ──────────────────────────────────────────────── */
export function Modal({ title, subtitle, onClose, children, testid }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} data-testid={testid}>
        <div className="modal-head">
          <div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>
          <button className="icon-btn" onClick={onClose} aria-label="Close" data-testid="modal-close" type="button"><X size={16} /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

/* ── small pieces ───────────────────────────────────────── */
export function Avatar({ name, size }) {
  const c = colorFor(name);
  return (
    <div className={`avatar ${size === "lg" ? "lg" : ""}`} style={{ background: `linear-gradient(135deg, ${c}, ${c}99)` }}>
      {initials(name)}
    </div>
  );
}

export const Badge = ({ tone = "gray", dot, children, ...rest }) => (
  <span className={`badge ${tone}`} {...rest}>{dot && <i className="bdot" />}{children}</span>
);

/** Wraps a number and flashes green/red whenever it moves. */
export function Flash({ value, children, className = "" }) {
  const prev = useRef(value);
  const [dir, setDir] = useState(0);
  useEffect(() => {
    if (value > prev.current) setDir(1);
    else if (value < prev.current) setDir(-1);
    prev.current = value;
    const t = setTimeout(() => setDir(0), 700);
    return () => clearTimeout(t);
  }, [value]);
  return <span className={`${className} ${dir > 0 ? "flash-up" : dir < 0 ? "flash-down" : ""}`}>{children}</span>;
}

export const Empty = ({ icon: I, title, text, testid }) => (
  <div className="empty" data-testid={testid}>
    {I && <I />}
    <b>{title}</b>
    <span>{text}</span>
  </div>
);

export const Skeleton = ({ h = 16, w = "100%", style }) => <div className="skeleton" style={{ height: h, width: w, ...style }} />;
