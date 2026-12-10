import React, { useEffect, useMemo, useRef, useState } from "react";
import { X, Zap, Wifi, WifiOff } from "lucide-react";
import { api, genIdempotencyKey } from "../api";
import { usePoll, useLiveBook } from "../hooks";
import { fmtINR, fmtPx, fmtPct, fmtNum, cls } from "../format";
import { Sparkline, CandleChart, DepthChart } from "../components/charts";
import { Badge, Flash, useToast } from "../components/ui";

function Watchlist({ market, symbol, setSymbol }) {
  return (
    <div className="card card-pad" style={{ padding: 10 }} data-testid="watchlist">
      <div className="card-title" style={{ padding: "8px 10px 0" }}><h3>Watchlist</h3></div>
      {market.map((r) => (
        <div key={r.symbol} className={`wl-item ${r.symbol === symbol ? "on" : ""}`} onClick={() => setSymbol(r.symbol)} data-testid={`watch-${r.symbol}`}>
          <div className="l"><b>{r.symbol}</b><span>{r.sector}</span></div>
          <Sparkline data={r.spark} width={52} height={24} fill={false} />
          <div className="r">
            <Flash value={r.last_price}>{fmtPx(r.last_price)}</Flash>
            <small className={cls(r.change_pct)}>{fmtPct(r.change_pct)}</small>
          </div>
        </div>
      ))}
    </div>
  );
}

function OrderBook({ book, onPick }) {
  const asks = (book?.asks || []).slice(0, 8);
  const bids = (book?.bids || []).slice(0, 8);
  const max = Math.max(1, ...asks.map((l) => l.qty), ...bids.map((l) => l.qty));
  const cumA = []; asks.reduce((s, l, i) => (cumA[i] = s + l.qty), 0);
  const cumB = []; bids.reduce((s, l, i) => (cumB[i] = s + l.qty), 0);
  const spread = asks[0] && bids[0] ? asks[0].price - bids[0].price : null;
  return (
    <div className="book" data-testid="order-book">
      <div className="book-head"><span>Price</span><span>Size</span><span>Total</span></div>
      {[...asks].reverse().map((l, ri) => {
        const i = asks.length - 1 - ri;
        return (
          <div className="book-row ask" key={l.price} onClick={() => onPick(l.price)} data-testid="ask-row">
            <div className="bar" style={{ width: `${(l.qty / max) * 100}%` }} />
            <span className="down">{fmtPx(l.price)}</span><span>{fmtNum(l.qty)}</span><span className="muted">{fmtNum(cumA[i])}</span>
          </div>
        );
      })}
      <div className="book-mid">
        <b>{book?.last_traded_price ? fmtPx(book.last_traded_price) : "—"}</b>
        <span className="muted" style={{ fontSize: 11 }}>SPREAD {spread !== null ? spread.toFixed(2) : "—"}</span>
      </div>
      {bids.map((l, i) => (
        <div className="book-row bid" key={l.price} onClick={() => onPick(l.price)} data-testid="bid-row">
          <div className="bar" style={{ width: `${(l.qty / max) * 100}%` }} />
          <span className="up">{fmtPx(l.price)}</span><span>{fmtNum(l.qty)}</span><span className="muted">{fmtNum(cumB[i])}</span>
        </div>
      ))}
    </div>
  );
}

function Ticket({ symbol, row, book, refresh, picked }) {
  const toast = useToast();
  const [side, setSide] = useState("BUY");
  const [type, setType] = useState("LIMIT");
  const [price, setPrice] = useState("");
  const [qty, setQty] = useState("10");
  const [busy, setBusy] = useState(false);
  const [fb, setFb] = useState(null);
  const priceTouched = useRef(false);
  const lastSym = useRef(symbol);

  useEffect(() => {
    if (lastSym.current !== symbol) { lastSym.current = symbol; priceTouched.current = false; setFb(null); }
    if (!priceTouched.current && row) setPrice(row.last_price.toFixed(2));
  }, [symbol, row]);

  // a click on an order-book price (see Trade) pre-fills the ticket
  useEffect(() => {
    if (!picked) return;
    priceTouched.current = true;
    setPrice(picked.price.toFixed(2));
    setType("LIMIT");
  }, [picked]);

  const ref = type === "LIMIT" ? parseFloat(price) : (side === "BUY" ? book?.asks?.[0]?.price : book?.bids?.[0]?.price) || row?.last_price;
  const est = (Number(qty) || 0) * (ref || 0);

  async function submit() {
    setFb(null);
    const q = Number(qty), p = Number(price);
    if (!Number.isInteger(q) || q <= 0) return setFb({ ok: false, msg: "Quantity must be a whole number greater than 0" });
    if (type === "LIMIT" && !(p > 0)) return setFb({ ok: false, msg: "Enter a valid limit price" });
    setBusy(true);
    try {
      const o = await api.placeOrder({ symbol, side, type, price: p, qty: q, idempotencyKey: genIdempotencyKey() });
      const msg = `${o.side} ${o.quantity} ${o.symbol} · ${o.status}${o.filled_qty ? ` (${o.filled_qty}/${o.quantity} filled)` : ""}`;
      setFb({ ok: o.status !== "REJECTED", msg });
      toast(o.status === "REJECTED" ? "error" : "success", o.status === "FILLED" ? "Order filled" : o.status === "REJECTED" ? "Order rejected" : "Order placed", msg);
      refresh();
    } catch (e) {
      setFb({ ok: false, msg: e.message });
      toast("error", "Order failed", e.message);
    } finally { setBusy(false); }
  }

  return (
    <div className="card card-pad ticket" data-testid="order-ticket">
      <div className="card-title"><h3>Place order · {symbol}</h3><Zap size={14} className="muted" /></div>
      <div className="seg">
        <button className={`${side === "BUY" ? "on buy" : ""}`} onClick={() => setSide("BUY")} data-testid="side-buy">BUY</button>
        <button className={`${side === "SELL" ? "on sell" : ""}`} onClick={() => setSide("SELL")} data-testid="side-sell">SELL</button>
      </div>
      <div className="seg" style={{ marginBottom: 16 }}>
        <button className={type === "LIMIT" ? "on" : ""} onClick={() => setType("LIMIT")} data-testid="type-limit">LIMIT</button>
        <button className={type === "MARKET" ? "on" : ""} onClick={() => setType("MARKET")} data-testid="type-market">MARKET</button>
      </div>
      {type === "LIMIT" && (
        <div className="field">
          <label htmlFor="o-price">Limit price (₹)</label>
          <input id="o-price" className="input mono" type="number" step="0.01" value={price} data-testid="order-price"
            onChange={(e) => { priceTouched.current = true; setPrice(e.target.value); }} />
        </div>
      )}
      <div className="field">
        <label htmlFor="o-qty">Quantity</label>
        <input id="o-qty" className="input mono" type="number" min="1" step="1" value={qty} data-testid="order-qty" onChange={(e) => setQty(e.target.value)} />
      </div>
      <div className="est"><span className="muted">Est. value</span><b data-testid="order-est">{fmtINR(est)}</b></div>
      <button className={`btn block ${side === "BUY" ? "buy" : "sell"}`} onClick={submit} disabled={busy} data-testid="order-submit">
        {busy ? "Submitting…" : `Place ${side} order`}
      </button>
      {fb && <div className={`feedback ${fb.ok ? "ok" : "err"}`} data-testid="order-feedback" role="status">{fb.msg}</div>}
    </div>
  );
}

function OpenOrders({ symbol, orders, onCancel }) {
  const open = (orders || []).filter((o) => o.symbol === symbol && (o.status === "OPEN" || o.status === "PARTIAL"));
  return (
    <div className="card card-pad" data-testid="open-orders" style={{ marginTop: 16 }}>
      <div className="card-title"><h3>Open orders · {symbol}</h3><Badge tone="blue">{open.length}</Badge></div>
      {open.length === 0 ? <div className="muted" style={{ fontSize: 13 }}>No resting orders for {symbol}.</div> : open.map((o) => (
        <div className="feed-item" key={o.id} data-testid="open-order-row">
          <div className={`feed-ic ${o.side === "BUY" ? "buy" : "sell"}`} style={{ fontSize: 10, fontWeight: 800 }}>{o.side}</div>
          <div className="grow"><b className="mono">{o.quantity - o.filled_qty} @ {fmtPx(o.price)}</b><span>{o.status}</span></div>
          <button className="icon-btn" onClick={() => onCancel(o.id)} aria-label="Cancel order" data-testid={`cancel-${o.id}`}><X size={14} /></button>
        </div>
      ))}
    </div>
  );
}

export default function Trade({ market, symbol, setSymbol, refreshSummary }) {
  const toast = useToast();
  const row = market.find((r) => r.symbol === symbol);
  const { book, mode } = useLiveBook(symbol);
  const candles = usePoll(() => api.history(symbol, 90), 1500, [symbol]);
  const tape = usePoll(() => api.tape(symbol, 14), 1200, [symbol]);
  const orders = usePoll(() => api.listOrders(), 2000, []);

  const refresh = () => { orders.refresh(); refreshSummary && refreshSummary(); };
  async function cancel(id) {
    try { await api.cancelOrder(id); toast("info", "Order cancelled"); refresh(); }
    catch (e) { toast("error", "Could not cancel", e.message); }
  }

  const [picked, setPicked] = useState(null);
  const pick = (price) => setPicked({ price, n: Date.now() });

  return (
    <div className="page" data-testid="trade-page">
      <div className="trade">
        <Watchlist market={market} symbol={symbol} setSymbol={setSymbol} />

        <div style={{ display: "grid", gap: 16, minWidth: 0 }}>
          <div className="card card-pad">
            <div className="sym-head">
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <b style={{ fontSize: 20 }} data-testid="trade-symbol">{symbol}</b>
                  <span className="muted">{row?.name}</span>
                  <Badge tone={mode === "ws" ? "green" : "amber"} dot>{mode === "ws" ? <><Wifi size={11} /> WebSocket</> : mode === "poll" ? <><WifiOff size={11} /> Polling</> : "Connecting"}</Badge>
                </div>
                <div style={{ display: "flex", alignItems: "baseline", gap: 14, marginTop: 8 }}>
                  <span className="big mono" data-testid="trade-price"><Flash value={row?.last_price ?? 0}>{row ? fmtINR(row.last_price) : "—"}</Flash></span>
                  <span className={`mono ${cls(row?.change_pct)}`} style={{ fontSize: 15, fontWeight: 600 }}>{row ? fmtPct(row.change_pct) : ""}</span>
                </div>
              </div>
              <div className="stats-inline">
                <div><small>Bid</small><span className="up">{fmtPx(row?.best_bid)}</span></div>
                <div><small>Ask</small><span className="down">{fmtPx(row?.best_ask)}</span></div>
                <div><small>High</small>{fmtPx(row?.high)}</div>
                <div><small>Low</small>{fmtPx(row?.low)}</div>
                <div><small>Volume</small>{fmtNum(row?.volume)}</div>
              </div>
            </div>
            <div style={{ marginTop: 14 }}><CandleChart candles={candles.data || []} height={330} /></div>
          </div>

          <div className="two-col">
            <div className="card card-pad">
              <div className="card-title"><h3>Order book</h3><span className="muted" style={{ fontSize: 11 }}>click a price to fill the ticket</span></div>
              <OrderBook book={book} onPick={pick} />
            </div>
            <div style={{ display: "grid", gap: 16, alignContent: "start" }}>
              <div className="card card-pad">
                <div className="card-title"><h3>Market depth</h3></div>
                <DepthChart bids={book?.bids || []} asks={book?.asks || []} height={170} />
              </div>
              <div className="card card-pad" data-testid="trade-tape">
                <div className="card-title"><h3>Recent prints</h3></div>
                <div className="book-head" style={{ gridTemplateColumns: "1fr 1fr 1fr", display: "grid" }}><span>Time</span><span>Price</span><span>Size</span></div>
                {(tape.data || []).slice(0, 9).map((t, i) => (
                  <div className="tape-row" key={t.t + "-" + i}>
                    <span className="muted">{new Date(t.t * 1000).toLocaleTimeString("en-GB")}</span>
                    <span className={t.side === "BUY" ? "up" : "down"}>{fmtPx(t.price)}</span>
                    <span>{t.qty}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className="ticket-col">
          <Ticket symbol={symbol} row={row} book={book} refresh={refresh} picked={picked} />
          <OpenOrders symbol={symbol} orders={orders.data} onCancel={cancel} />
        </div>
      </div>
    </div>
  );
}
