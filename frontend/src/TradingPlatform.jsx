import { useState, useEffect, useCallback, useRef } from "react";
import { api, genIdempotencyKey } from "./api.js";

// ─── Fonts ───────────────────────────────────────────────────────────────────
const fontLink = document.createElement("link");
fontLink.href = "https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap";
fontLink.rel = "stylesheet";
document.head.appendChild(fontLink);

const SYMBOLS = ["AAPL", "TSLA", "GOOGL", "MSFT", "NVDA"];
const SYMBOL_INFO = {
  AAPL: { name: "Apple Inc.", sector: "Hardware" },
  TSLA: { name: "Tesla Inc.", sector: "Automotive" },
  GOOGL: { name: "Alphabet Inc.", sector: "Internet" },
  MSFT: { name: "Microsoft Corp.", sector: "Software" },
  NVDA: { name: "NVIDIA Corp.", sector: "Semiconductors" },
};

const CYAN = "#3FE0D0";
const AMBER = "#FFB84D";
const RED = "#FF5C7A";

const fmt = (n, d = 2) => Number(n ?? 0).toFixed(d);
const fmtCur = (n) => `₹${Number(n ?? 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const fmtCompact = (n) => `₹${Number(n ?? 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

const glass = (opacity = 0.04) => ({
  background: `rgba(255,255,255,${opacity})`,
  backdropFilter: "blur(20px) saturate(140%)",
  WebkitBackdropFilter: "blur(20px) saturate(140%)",
  border: "1px solid rgba(255,255,255,0.08)",
});

const fonts = { display: "'Space Grotesk', sans-serif", mono: "'JetBrains Mono', monospace" };

// ─── Background ───────────────────────────────────────────────────────────────
function BackgroundLayer() {
  return (
    <div style={{
      position: "fixed", inset: 0, zIndex: 0, overflow: "hidden",
      background: "radial-gradient(ellipse 80% 60% at 20% -10%, rgba(63,224,208,0.10), transparent 60%), radial-gradient(ellipse 70% 50% at 100% 10%, rgba(255,184,77,0.06), transparent 60%), #07090d",
    }}>
      <div style={{
        position: "absolute", inset: 0,
        backgroundImage: "linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px)",
        backgroundSize: "48px 48px",
        maskImage: "radial-gradient(ellipse 70% 70% at 50% 30%, black 0%, transparent 75%)",
      }} />
      <svg style={{ position: "absolute", inset: 0, opacity: 0.025, width: "100%", height: "100%" }}>
        <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch" /></filter>
        <rect width="100%" height="100%" filter="url(#grain)" />
      </svg>
    </div>
  );
}

function PulseDot({ color = CYAN }) {
  return (
    <span style={{ position: "relative", width: 7, height: 7, display: "inline-block" }}>
      <span style={{ position: "absolute", inset: 0, borderRadius: "50%", background: color, animation: "pulseDot 2s ease-out infinite" }} />
      <span style={{ position: "absolute", inset: 0, borderRadius: "50%", background: color }} />
    </span>
  );
}

// ─── Header ───────────────────────────────────────────────────────────────────
function Header({ tab, setTab, balance, connected }) {
  return (
    <div style={{
      ...glass(0.035), position: "sticky", top: 0, zIndex: 100, padding: "0 28px", height: 64,
      display: "flex", alignItems: "center", justifyContent: "space-between",
      borderTop: "none", borderLeft: "none", borderRight: "none",
      boxShadow: "0 1px 0 rgba(255,255,255,0.04), 0 20px 40px -20px rgba(0,0,0,0.6)",
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
        <div style={{
          width: 34, height: 34, borderRadius: 9, background: `linear-gradient(135deg, ${CYAN}, #1a8f82)`,
          display: "flex", alignItems: "center", justifyContent: "center",
          boxShadow: `0 4px 16px -2px ${CYAN}55, inset 0 1px 0 rgba(255,255,255,0.3)`,
        }}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
            <path d="M3 17L9 11L13 15L21 7" stroke="#04201c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M15 7H21V13" stroke="#04201c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <div>
          <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 16, letterSpacing: "-0.02em", color: "#fff", lineHeight: 1.1 }}>
            NEXUS<span style={{ color: CYAN }}>TRADE</span>
          </div>
          <div style={{ fontFamily: fonts.mono, fontSize: 9.5, letterSpacing: "0.12em", color: "rgba(255,255,255,0.32)", textTransform: "uppercase" }}>
            Matching engine v2.4
          </div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 4, ...glass(0.03), padding: 4, borderRadius: 12 }}>
        {["TRADE", "PORTFOLIO", "HISTORY", "ORDERS"].map(t => (
          <button key={t} onClick={() => setTab(t)} style={{
            padding: "7px 16px", borderRadius: 9, border: "none", cursor: "pointer",
            background: tab === t ? "rgba(255,255,255,0.09)" : "transparent",
            color: tab === t ? "#fff" : "rgba(255,255,255,0.4)",
            fontFamily: fonts.display, fontWeight: 600, fontSize: 12.5, letterSpacing: "0.01em",
            transition: "all .2s cubic-bezier(.4,0,.2,1)",
            boxShadow: tab === t ? "0 1px 0 rgba(255,255,255,0.06), 0 4px 12px -4px rgba(0,0,0,0.4)" : "none",
          }}>{t}</button>
        ))}
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6, fontFamily: fonts.mono, fontSize: 11, color: connected ? "rgba(255,255,255,0.4)" : RED }}>
          <PulseDot color={connected ? CYAN : RED} /> {connected ? "LIVE · BACKEND CONNECTED" : "OFFLINE · BACKEND UNREACHABLE"}
        </div>
        <div style={{ textAlign: "right" }}>
          <div style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.32)", letterSpacing: "0.08em" }}>BUYING POWER</div>
          <div style={{ fontFamily: fonts.mono, fontSize: 14, fontWeight: 600, color: CYAN }}>{fmtCur(balance)}</div>
        </div>
      </div>
    </div>
  );
}

function TickerBar({ tickers }) {
  return (
    <div style={{ ...glass(0.02), borderTop: "none", borderLeft: "none", borderRight: "none", padding: "0 28px", height: 38, display: "flex", alignItems: "center", gap: 28, overflow: "hidden" }}>
      {SYMBOLS.map(sym => {
        const t = tickers[sym];
        const chg = t?.change_pct ?? 0;
        const up = chg >= 0;
        return (
          <div key={sym} style={{ display: "flex", alignItems: "center", gap: 7, fontFamily: fonts.mono, fontSize: 12, whiteSpace: "nowrap" }}>
            <span style={{ fontWeight: 600, color: "rgba(255,255,255,0.55)" }}>{sym}</span>
            <span style={{ color: up ? CYAN : RED, fontWeight: 500 }}>₹{fmt(t?.last_price)}</span>
            <span style={{ fontSize: 10.5, color: up ? "rgba(63,224,208,0.65)" : "rgba(255,92,122,0.65)" }}>{up ? "▲" : "▼"} {fmt(Math.abs(chg), 2)}%</span>
          </div>
        );
      })}
      <div style={{ marginLeft: "auto", fontFamily: fonts.mono, fontSize: 10, color: "rgba(255,255,255,0.25)", letterSpacing: "0.1em" }}>NSE · BSE · REAL-TIME FEED</div>
    </div>
  );
}

function StockPanel({ tickers, selected, onSelect }) {
  return (
    <div style={{ ...glass(0.025), borderTop: "none", borderBottom: "none", borderLeft: "none", display: "flex", flexDirection: "column", overflow: "hidden" }}>
      <div style={{ padding: "16px 18px 10px", fontFamily: fonts.mono, fontSize: 10, fontWeight: 600, letterSpacing: "0.14em", color: "rgba(255,255,255,0.3)", textTransform: "uppercase" }}>Watchlist</div>
      <div style={{ padding: "4px 10px", flex: 1, overflowY: "auto" }}>
        {SYMBOLS.map(sym => {
          const t = tickers[sym];
          const chg = t?.change_pct ?? 0;
          const isUp = chg >= 0;
          const active = selected === sym;
          return (
            <div key={sym} onClick={() => onSelect(sym)} style={{
              padding: "12px 14px", borderRadius: 12, marginBottom: 4, cursor: "pointer",
              background: active ? "rgba(63,224,208,0.07)" : "transparent",
              border: `1px solid ${active ? "rgba(63,224,208,0.22)" : "transparent"}`,
              transition: "all .18s cubic-bezier(.4,0,.2,1)", position: "relative", overflow: "hidden",
            }}>
              {active && <div style={{ position: "absolute", left: 0, top: 10, bottom: 10, width: 2.5, borderRadius: 2, background: CYAN, boxShadow: `0 0 8px ${CYAN}` }} />}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 14, color: "#fff", letterSpacing: "-0.01em" }}>{sym}</div>
                  <div style={{ fontSize: 10.5, color: "rgba(255,255,255,0.3)", marginTop: 1, fontFamily: fonts.mono }}>{SYMBOL_INFO[sym].sector}</div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div style={{ fontFamily: fonts.mono, fontWeight: 600, fontSize: 13.5, color: isUp ? CYAN : RED }}>₹{fmt(t?.last_price)}</div>
                  <div style={{ fontFamily: fonts.mono, fontSize: 10.5, color: isUp ? "rgba(63,224,208,0.6)" : "rgba(255,92,122,0.6)" }}>{isUp ? "▲" : "▼"} {fmt(Math.abs(chg), 2)}%</div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function OrderBook({ symbol, book }) {
  if (!book) return <div style={{ ...glass(0.03), borderRadius: 18, padding: 18, fontFamily: fonts.mono, fontSize: 12, color: "rgba(255,255,255,0.3)" }}>Loading order book…</div>;
  const maxQty = Math.max(...[...book.bids, ...book.asks].map(r => r.qty), 1);
  return (
    <div style={{ ...glass(0.03), borderRadius: 18, padding: "16px 18px", boxShadow: "0 24px 48px -24px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.05)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 14 }}>
        <span style={{ fontFamily: fonts.mono, fontSize: 10.5, fontWeight: 600, letterSpacing: "0.12em", color: "rgba(255,255,255,0.35)", textTransform: "uppercase" }}>Order Book</span>
        <span style={{ fontFamily: fonts.mono, fontSize: 10, color: "rgba(255,255,255,0.25)" }}>{symbol} · LIVE FROM ENGINE</span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 0 }}>
        <div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 4, marginBottom: 8 }}>
            <span style={{ fontFamily: fonts.mono, fontSize: 9, color: "rgba(255,255,255,0.3)" }}>ASK</span>
            <span style={{ fontFamily: fonts.mono, fontSize: 9, color: "rgba(255,255,255,0.3)", textAlign: "right" }}>QTY</span>
          </div>
          {[...book.asks].reverse().map((row, i) => (
            <div key={i} style={{ position: "relative", marginBottom: 3, height: 20 }}>
              <div style={{ position: "absolute", right: 0, top: 0, bottom: 0, background: "linear-gradient(90deg, transparent, rgba(255,92,122,0.12))", width: `${(row.qty / maxQty) * 100}%`, borderRadius: 4 }} />
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 4, padding: "2px 6px", position: "relative", height: "100%", alignItems: "center" }}>
                <span style={{ fontFamily: fonts.mono, fontSize: 12, color: RED, fontWeight: 500 }}>{fmt(row.price)}</span>
                <span style={{ fontFamily: fonts.mono, fontSize: 11.5, color: "rgba(255,255,255,0.4)", textAlign: "right" }}>{row.qty.toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
        <div style={{ borderLeft: "1px solid rgba(255,255,255,0.06)", paddingLeft: 12 }}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 4, marginBottom: 8 }}>
            <span style={{ fontFamily: fonts.mono, fontSize: 9, color: "rgba(255,255,255,0.3)" }}>BID</span>
            <span style={{ fontFamily: fonts.mono, fontSize: 9, color: "rgba(255,255,255,0.3)", textAlign: "right" }}>QTY</span>
          </div>
          {book.bids.map((row, i) => (
            <div key={i} style={{ position: "relative", marginBottom: 3, height: 20 }}>
              <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, background: "linear-gradient(90deg, rgba(63,224,208,0.12), transparent)", width: `${(row.qty / maxQty) * 100}%`, borderRadius: 4 }} />
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 4, padding: "2px 6px", position: "relative", height: "100%", alignItems: "center" }}>
                <span style={{ fontFamily: fonts.mono, fontSize: 12, color: CYAN, fontWeight: 500 }}>{fmt(row.price)}</span>
                <span style={{ fontFamily: fonts.mono, fontSize: 11.5, color: "rgba(255,255,255,0.4)", textAlign: "right" }}>{row.qty.toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
      <div style={{ margin: "12px -18px -16px", padding: "10px 18px", borderTop: "1px solid rgba(255,255,255,0.06)", background: "rgba(255,255,255,0.015)", borderRadius: "0 0 18px 18px", display: "flex", justifyContent: "center", alignItems: "baseline", gap: 6 }}>
        <span style={{ fontFamily: fonts.mono, fontSize: 15, fontWeight: 700, color: "#fff" }}>₹{fmt(book.last_traded_price)}</span>
        <span style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.3)", letterSpacing: "0.08em" }}>LAST TRADED</span>
      </div>
    </div>
  );
}

function GlassInput(props) {
  return (
    <input {...props} style={{
      width: "100%", background: "rgba(255,255,255,0.04)", border: "1px solid rgba(255,255,255,0.09)",
      borderRadius: 10, padding: "9px 12px", color: "#fff", fontFamily: fonts.mono, fontSize: 13.5,
      outline: "none", boxSizing: "border-box", transition: "border-color .15s", ...props.style,
    }}
      onFocus={e => { e.target.style.borderColor = "rgba(63,224,208,0.45)"; props.onFocus?.(e); }}
      onBlur={e => { e.target.style.borderColor = "rgba(255,255,255,0.09)"; props.onBlur?.(e); }}
    />
  );
}

function OrderForm({ symbol, price, onSubmit, submitting }) {
  const [side, setSide] = useState("BUY");
  const [type, setType] = useState("LIMIT");
  const [limitPrice, setLimitPrice] = useState(fmt(price));
  const [qty, setQty] = useState("10");

  useEffect(() => { setLimitPrice(fmt(price)); }, [symbol, price]);

  const isBuy = side === "BUY";
  const total = (parseFloat(limitPrice) || price || 0) * (parseInt(qty) || 0);
  const accent = isBuy ? CYAN : RED;

  return (
    <div style={{ ...glass(0.03), borderRadius: 18, padding: 18, boxShadow: "0 24px 48px -24px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.05)" }}>
      <div style={{ fontFamily: fonts.mono, fontSize: 10.5, fontWeight: 600, letterSpacing: "0.12em", color: "rgba(255,255,255,0.35)", textTransform: "uppercase", marginBottom: 14 }}>Place Order</div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6, marginBottom: 14 }}>
        {["BUY", "SELL"].map(s => {
          const a = s === "BUY" ? CYAN : RED;
          const active = side === s;
          return (
            <button key={s} onClick={() => setSide(s)} style={{
              padding: "11px 0", borderRadius: 12, border: `1px solid ${active ? a + "55" : "rgba(255,255,255,0.07)"}`,
              cursor: "pointer", background: active ? `${a}1a` : "rgba(255,255,255,0.02)",
              color: active ? a : "rgba(255,255,255,0.35)", fontFamily: fonts.display, fontWeight: 700,
              fontSize: 13.5, letterSpacing: "0.02em", transition: "all .18s cubic-bezier(.4,0,.2,1)",
              boxShadow: active ? `0 4px 16px -4px ${a}44, inset 0 1px 0 rgba(255,255,255,0.08)` : "none",
            }}>{s}</button>
          );
        })}
      </div>

      <div style={{ marginBottom: 12 }}>
        <span style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.3)", letterSpacing: "0.1em", marginBottom: 6, display: "block" }}>ORDER TYPE</span>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
          {["LIMIT", "MARKET"].map(t => (
            <button key={t} onClick={() => setType(t)} style={{
              padding: "7px 0", borderRadius: 9, border: "1px solid",
              borderColor: type === t ? "rgba(255,255,255,0.16)" : "rgba(255,255,255,0.06)",
              background: type === t ? "rgba(255,255,255,0.06)" : "transparent",
              color: type === t ? "#fff" : "rgba(255,255,255,0.3)", fontFamily: fonts.mono, fontSize: 11,
              fontWeight: 600, cursor: "pointer", transition: "all .15s",
            }}>{t}</button>
          ))}
        </div>
      </div>

      {type === "LIMIT" && (
        <div style={{ marginBottom: 10 }}>
          <span style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.3)", letterSpacing: "0.1em", marginBottom: 6, display: "block" }}>LIMIT PRICE (₹)</span>
          <GlassInput value={limitPrice} onChange={e => setLimitPrice(e.target.value)} type="number" step="0.01" />
        </div>
      )}

      <div style={{ marginBottom: 14 }}>
        <span style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.3)", letterSpacing: "0.1em", marginBottom: 6, display: "block" }}>QUANTITY</span>
        <GlassInput value={qty} onChange={e => setQty(e.target.value)} type="number" min="1" />
      </div>

      <div style={{ background: "rgba(255,255,255,0.025)", borderRadius: 10, padding: "10px 12px", marginBottom: 14, display: "flex", justifyContent: "space-between", alignItems: "center", border: "1px solid rgba(255,255,255,0.04)" }}>
        <span style={{ fontFamily: fonts.mono, fontSize: 10.5, color: "rgba(255,255,255,0.35)" }}>EST. VALUE</span>
        <span style={{ fontFamily: fonts.mono, fontSize: 14, fontWeight: 600, color: accent }}>{fmtCur(total)}</span>
      </div>

      <button
        disabled={submitting}
        onClick={() => onSubmit({ side, type, price: parseFloat(limitPrice) || price, qty: parseInt(qty) || 1, symbol })}
        style={{
          width: "100%", padding: "13px 0", borderRadius: 12, border: "none", cursor: submitting ? "wait" : "pointer",
          background: `linear-gradient(135deg, ${accent}, ${isBuy ? "#1a8f82" : "#a82e48"})`,
          color: isBuy ? "#04201c" : "#250410", fontFamily: fonts.display, fontWeight: 700, fontSize: 14,
          letterSpacing: "0.03em", boxShadow: `0 8px 24px -6px ${accent}55, inset 0 1px 0 rgba(255,255,255,0.3)`,
          opacity: submitting ? 0.6 : 1, transition: "opacity .15s, transform .15s",
        }}
      >
        {submitting ? "SUBMITTING…" : `${isBuy ? "↑" : "↓"} PLACE ${side} ORDER`}
      </button>
    </div>
  );
}

function Toast({ toasts }) {
  return (
    <div style={{ position: "fixed", bottom: 24, right: 24, zIndex: 9999, display: "flex", flexDirection: "column", gap: 10 }}>
      {toasts.map(t => {
        const color = t.type === "success" ? CYAN : t.type === "error" ? RED : AMBER;
        return (
          <div key={t.id} style={{
            ...glass(0.06), borderRadius: 14, padding: "13px 18px", minWidth: 300, fontFamily: fonts.mono,
            fontSize: 12.5, color: "#fff",
            boxShadow: `0 16px 40px -8px rgba(0,0,0,0.6), 0 0 0 1px ${color}33, inset 0 1px 0 rgba(255,255,255,0.08)`,
            animation: "toastIn .35s cubic-bezier(.16,1,.3,1)", display: "flex", alignItems: "center", gap: 10,
          }}>
            <span style={{ width: 6, height: 6, borderRadius: "50%", background: color, boxShadow: `0 0 8px ${color}`, flexShrink: 0 }} />
            {t.msg}
          </div>
        );
      })}
    </div>
  );
}

function MetricCard({ label, value, color, accent }) {
  return (
    <div style={{ ...glass(0.03), borderRadius: 16, padding: "16px 18px", flex: 1, boxShadow: "0 16px 32px -16px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.05)", position: "relative", overflow: "hidden" }}>
      {accent && <div style={{ position: "absolute", top: -30, right: -30, width: 90, height: 90, borderRadius: "50%", background: `${accent}22`, filter: "blur(20px)" }} />}
      <div style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.35)", letterSpacing: "0.1em", marginBottom: 8 }}>{label}</div>
      <div style={{ fontFamily: fonts.mono, fontSize: 22, fontWeight: 700, color: color || "#fff", letterSpacing: "-0.01em" }}>{value}</div>
    </div>
  );
}

function PortfolioPanel({ positions, balance }) {
  const currentVal = positions.reduce((acc, p) => acc + (p.market_value || 0), 0);
  const pnl = positions.reduce((acc, p) => acc + (p.unrealized_pnl || 0), 0);

  return (
    <div style={{ flex: 1, overflowY: "auto" }}>
      <div style={{ display: "flex", gap: 12, marginBottom: 16 }}>
        <MetricCard label="CASH BALANCE" value={fmtCompact(balance)} color={CYAN} accent={CYAN} />
        <MetricCard label="PORTFOLIO VALUE" value={fmtCompact(currentVal)} accent="#fff" />
        <MetricCard label="TOTAL P&L" value={`${pnl >= 0 ? "+" : ""}${fmtCompact(pnl)}`} color={pnl >= 0 ? CYAN : RED} accent={pnl >= 0 ? CYAN : RED} />
      </div>

      <div style={{ fontFamily: fonts.mono, fontSize: 10, fontWeight: 600, letterSpacing: "0.12em", color: "rgba(255,255,255,0.3)", marginBottom: 10, textTransform: "uppercase" }}>Holdings</div>
      {positions.length === 0 && <div style={{ color: "rgba(255,255,255,0.25)", fontSize: 12, fontFamily: fonts.mono, textAlign: "center", padding: 30 }}>No holdings yet — place a BUY order to get started</div>}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 8 }}>
        {positions.map(p => {
          const up = (p.unrealized_pnl || 0) >= 0;
          const pct = p.avg_cost > 0 ? ((p.current_price - p.avg_cost) / p.avg_cost) * 100 : 0;
          return (
            <div key={p.symbol} style={{ ...glass(0.03), borderRadius: 14, padding: "13px 15px", boxShadow: "0 12px 24px -12px rgba(0,0,0,0.4)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                <span style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 14, color: "#fff" }}>{p.symbol}</span>
                <span style={{ fontFamily: fonts.mono, fontSize: 12.5, fontWeight: 600, color: up ? CYAN : RED }}>{up ? "+" : ""}{fmtCompact(p.unrealized_pnl)}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span style={{ fontFamily: fonts.mono, fontSize: 11, color: "rgba(255,255,255,0.35)" }}>{p.quantity} sh @ ₹{fmt(p.avg_cost)}</span>
                <span style={{ fontFamily: fonts.mono, fontSize: 11, color: up ? "rgba(63,224,208,0.65)" : "rgba(255,92,122,0.65)" }}>{up ? "+" : ""}{fmt(pct)}%</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function TradeHistory({ trades }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 8 }}>
      {trades.length === 0 && <div style={{ color: "rgba(255,255,255,0.25)", fontSize: 12, fontFamily: fonts.mono, textAlign: "center", padding: 30, gridColumn: "1/-1" }}>No trades yet</div>}
      {trades.map(t => (
        <div key={t.id} style={{ ...glass(0.03), borderRadius: 14, padding: "13px 15px", boxShadow: "0 12px 24px -12px rgba(0,0,0,0.4)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
            <span style={{ fontFamily: fonts.mono, fontSize: 11, fontWeight: 700, color: t.side === "BUY" ? CYAN : RED, padding: "2px 8px", borderRadius: 6, background: t.side === "BUY" ? "rgba(63,224,208,0.12)" : "rgba(255,92,122,0.12)" }}>{t.side} {t.symbol}</span>
            <span style={{ fontFamily: fonts.mono, fontSize: 10, color: "rgba(255,255,255,0.3)" }}>{new Date(t.executed_at).toLocaleTimeString("en-IN", { hour12: false })}</span>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <span style={{ fontFamily: fonts.mono, fontSize: 12, color: "rgba(255,255,255,0.45)" }}>{t.quantity} × ₹{fmt(t.price)}</span>
            <span style={{ fontFamily: fonts.mono, fontSize: 12.5, fontWeight: 600, color: "#fff" }}>{fmtCur(t.price * t.quantity)}</span>
          </div>
          <div style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.25)", marginTop: 6 }}>{t.id}</div>
        </div>
      ))}
    </div>
  );
}

function OpenOrders({ orders, onCancel }) {
  const statusColor = (s) => s === "OPEN" || s === "PARTIAL" ? AMBER : s === "FILLED" ? CYAN : RED;
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 8 }}>
      {orders.length === 0 && <div style={{ color: "rgba(255,255,255,0.25)", fontSize: 12, fontFamily: fonts.mono, textAlign: "center", padding: 30, gridColumn: "1/-1" }}>No orders yet</div>}
      {orders.map(o => (
        <div key={o.id} style={{ ...glass(0.03), borderRadius: 14, padding: "13px 15px", boxShadow: "0 12px 24px -12px rgba(0,0,0,0.4)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
            <span style={{ fontFamily: fonts.mono, fontSize: 11, fontWeight: 700, color: o.side === "BUY" ? CYAN : RED }}>{o.side} {o.symbol}</span>
            <span style={{ fontFamily: fonts.mono, fontSize: 9.5, padding: "2px 8px", borderRadius: 6, background: `${statusColor(o.status)}1a`, color: statusColor(o.status), fontWeight: 600 }}>{o.status}</span>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontFamily: fonts.mono, fontSize: 12, color: "rgba(255,255,255,0.45)" }}>{o.filled_qty}/{o.quantity} @ {o.type === "MARKET" ? "MKT" : `₹${fmt(o.price)}`}</span>
            {(o.status === "OPEN" || o.status === "PARTIAL") && (
              <button onClick={() => onCancel(o.id)} style={{ background: "rgba(255,92,122,0.1)", border: "1px solid rgba(255,92,122,0.25)", borderRadius: 7, color: RED, fontFamily: fonts.mono, fontSize: 9.5, fontWeight: 600, padding: "3px 9px", cursor: "pointer" }}>CANCEL</button>
            )}
          </div>
          <div style={{ fontFamily: fonts.mono, fontSize: 9.5, color: "rgba(255,255,255,0.25)", marginTop: 6 }}>{o.id} · {new Date(o.created_at).toLocaleTimeString("en-IN", { hour12: false })}</div>
        </div>
      ))}
    </div>
  );
}

function SectionHeader({ title, sub }) {
  return (
    <div style={{ marginBottom: 22 }}>
      <h2 style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 24, color: "#fff", letterSpacing: "-0.02em", margin: 0 }}>{title}</h2>
      <p style={{ fontFamily: fonts.mono, fontSize: 12, color: "rgba(255,255,255,0.35)", marginTop: 4 }}>{sub}</p>
    </div>
  );
}

// ─── Main App ─────────────────────────────────────────────────────────────────
export default function TradingPlatform() {
  const [selected, setSelected] = useState("AAPL");
  const [tab, setTab] = useState("TRADE");
  const [connected, setConnected] = useState(false);
  const [tickers, setTickers] = useState({});
  const [book, setBook] = useState(null);
  const [balance, setBalance] = useState(0);
  const [positions, setPositions] = useState([]);
  const [trades, setTrades] = useState([]);
  const [orders, setOrders] = useState([]);
  const [toasts, setToasts] = useState([]);
  const [submitting, setSubmitting] = useState(false);

  const addToast = useCallback((msg, type = "success") => {
    const id = Date.now() + Math.random();
    setToasts(t => [...t, { id, msg, type }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 3500);
  }, []);

  // Poll backend health + tickers
  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        await api.health();
        if (cancelled) return;
        setConnected(true);
        const results = await Promise.all(SYMBOLS.map(s => api.getTicker(s).catch(() => null)));
        if (cancelled) return;
        const next = {};
        results.forEach((t, i) => { if (t) next[SYMBOLS[i]] = t; });
        setTickers(next);
      } catch {
        if (!cancelled) setConnected(false);
      }
    };
    poll();
    const id = setInterval(poll, 1500);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  // Poll order book for selected symbol
  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const b = await api.getOrderBook(selected);
        if (!cancelled) setBook(b);
      } catch { /* backend offline, ignore */ }
    };
    poll();
    const id = setInterval(poll, 1200);
    return () => { cancelled = true; clearInterval(id); };
  }, [selected]);

  // Poll account state (balance, portfolio, trades, orders)
  const refreshAccount = useCallback(async () => {
    try {
      const [bal, pf, tr, ord] = await Promise.all([
        api.getBalance(), api.getPortfolio(), api.listTrades(), api.listOrders(),
      ]);
      setBalance(bal.cash_balance);
      setPositions(pf);
      setTrades(tr);
      setOrders(ord);
    } catch { /* backend offline, ignore */ }
  }, []);

  useEffect(() => {
    refreshAccount();
    const id = setInterval(refreshAccount, 2000);
    return () => clearInterval(id);
  }, [refreshAccount]);

  const handleOrder = useCallback(async (order) => {
    setSubmitting(true);
    try {
      const result = await api.placeOrder({ ...order, idempotencyKey: genIdempotencyKey() });
      if (result.status === "REJECTED") {
        addToast(`Order rejected — order did not match`, "error");
      } else if (result.status === "FILLED") {
        addToast(`${order.side === "BUY" ? "BOUGHT" : "SOLD"} ${result.filled_qty} ${result.symbol} · order ${result.id.slice(0, 8)}`, "success");
      } else if (result.status === "PARTIAL") {
        addToast(`Partially filled: ${result.filled_qty}/${result.quantity} ${result.symbol}`, "info");
      } else {
        addToast(`Order placed — resting in book (${result.status})`, "info");
      }
      await refreshAccount();
    } catch (e) {
      addToast(`Order failed — ${e.message}`, "error");
    } finally {
      setSubmitting(false);
    }
  }, [addToast, refreshAccount]);

  const handleCancel = useCallback(async (orderId) => {
    try {
      await api.cancelOrder(orderId);
      addToast(`Order ${orderId.slice(0, 8)} cancelled`, "info");
      await refreshAccount();
    } catch (e) {
      addToast(`Cancel failed — ${e.message}`, "error");
    }
  }, [addToast, refreshAccount]);

  const curTicker = tickers[selected];

  return (
    <>
      <style>{`
        * { box-sizing: border-box; }
        ::-webkit-scrollbar { width: 5px; height: 5px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.08); border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: rgba(255,255,255,0.14); }
        input[type=number]::-webkit-inner-spin-button { opacity: 0.25; }
        @keyframes pulseDot { 0% { transform: scale(1); opacity: 0.7; } 70% { transform: scale(2.6); opacity: 0; } 100% { opacity: 0; } }
        @keyframes toastIn { from { opacity: 0; transform: translateX(24px) scale(0.96); } to { opacity: 1; transform: none; } }
        @keyframes fadeUp { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
        .fade-panel { animation: fadeUp .45s cubic-bezier(.16,1,.3,1); }
        @media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
      `}</style>

      <div style={{ position: "relative", minHeight: "100vh", fontFamily: fonts.display, color: "#fff" }}>
        <BackgroundLayer />
        <div style={{ position: "relative", zIndex: 1, display: "flex", flexDirection: "column", minHeight: "100vh" }}>
          <Header tab={tab} setTab={setTab} balance={balance} connected={connected} />
          <TickerBar tickers={tickers} />

          {!connected && (
            <div style={{ ...glass(0.03), margin: "16px 28px 0", borderRadius: 12, padding: "10px 16px", fontFamily: fonts.mono, fontSize: 12, color: AMBER, border: "1px solid rgba(255,184,77,0.25)" }}>
              Backend unreachable at the configured API URL. Start it with <code>uvicorn app.main:app --reload</code> and refresh — see README for setup.
            </div>
          )}

          {tab === "TRADE" && (
            <div className="fade-panel" style={{ display: "grid", gridTemplateColumns: "260px 1fr 300px", gap: 0, flex: 1, minHeight: 0 }}>
              <StockPanel tickers={tickers} selected={selected} onSelect={setSelected} />

              <div style={{ display: "flex", flexDirection: "column", overflow: "hidden", padding: "20px 22px", gap: 16 }}>
                <div style={{ ...glass(0.025), borderRadius: 18, padding: "18px 22px", boxShadow: "0 24px 48px -24px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.05)" }}>
                  <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
                    <div>
                      <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 19, letterSpacing: "-0.02em" }}>{selected}</div>
                      <div style={{ fontSize: 12, color: "rgba(255,255,255,0.35)", fontFamily: fonts.mono, marginTop: 2 }}>{SYMBOL_INFO[selected].name}</div>
                    </div>
                    <div style={{ textAlign: "right" }}>
                      <div style={{ fontFamily: fonts.mono, fontSize: 26, fontWeight: 700, color: (curTicker?.change_pct ?? 0) >= 0 ? CYAN : RED }}>₹{fmt(curTicker?.last_price)}</div>
                      <div style={{ fontFamily: fonts.mono, fontSize: 12, color: (curTicker?.change_pct ?? 0) >= 0 ? "rgba(63,224,208,0.7)" : "rgba(255,92,122,0.7)" }}>
                        {(curTicker?.change_pct ?? 0) >= 0 ? "▲ +" : "▼ "}{fmt(Math.abs(curTicker?.change_pct ?? 0), 2)}% today
                      </div>
                    </div>
                  </div>
                </div>

                <div style={{ flex: 1, overflowY: "auto" }}>
                  <OrderBook symbol={selected} book={book} />
                </div>
              </div>

              <div style={{ padding: "20px 18px", overflowY: "auto" }}>
                <OrderForm symbol={selected} price={curTicker?.last_price} onSubmit={handleOrder} submitting={submitting} />
              </div>
            </div>
          )}

          {tab === "PORTFOLIO" && (
            <div className="fade-panel" style={{ padding: "28px 32px", overflowY: "auto", flex: 1 }}>
              <div style={{ maxWidth: 1100, margin: "0 auto" }}>
                <SectionHeader title="Portfolio" sub="Live holdings, average cost basis, and unrealized P&L — from the real backend" />
                <PortfolioPanel positions={positions} balance={balance} />
              </div>
            </div>
          )}

          {tab === "HISTORY" && (
            <div className="fade-panel" style={{ padding: "28px 32px", overflowY: "auto", flex: 1 }}>
              <div style={{ maxWidth: 1100, margin: "0 auto" }}>
                <SectionHeader title="Trade History" sub={`${trades.length} executed trades · settled via ACID transaction`} />
                <TradeHistory trades={trades} />
              </div>
            </div>
          )}

          {tab === "ORDERS" && (
            <div className="fade-panel" style={{ padding: "28px 32px", overflowY: "auto", flex: 1 }}>
              <div style={{ maxWidth: 1100, margin: "0 auto" }}>
                <SectionHeader title="Orders" sub={`${orders.filter(o => o.status === "OPEN" || o.status === "PARTIAL").length} open · ${orders.length} total`} />
                <OpenOrders orders={orders} onCancel={handleCancel} />
              </div>
            </div>
          )}
        </div>
      </div>

      <Toast toasts={toasts} />
    </>
  );
}
