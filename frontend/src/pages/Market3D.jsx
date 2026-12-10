import React, { useEffect, useMemo, useRef } from "react";
import { MousePointer2 } from "lucide-react";
import { api } from "../api";
import { useLiveBook } from "../hooks";
import { fmtPx, fmtNum, fmtPct, cls } from "../format";
import { ThreeCanvas, initTerrain, TERRAIN_ROWS } from "../components/three3d";
import { Badge } from "../components/ui";

const SYMBOLS = ["AAPL", "TSLA", "GOOGL", "MSFT", "NVDA"];

export default function Market3D({ market, symbol, setSymbol }) {
  const { book, mode } = useLiveBook(symbol);
  const dataRef = useRef({ version: 0, history: [] });

  // reset the landscape when the symbol changes, then back-fill it with the server's recent snapshots
  useEffect(() => {
    let alive = true;
    dataRef.current = { version: dataRef.current.version + 1, history: [] };
    api.bookHistory(symbol, TERRAIN_ROWS).then((past) => {
      if (!alive) return;
      const d = dataRef.current;
      const seen = new Set(d.history.map((h) => h.ts));
      d.history = [...d.history, ...past.filter((p) => !seen.has(p.ts))].slice(0, TERRAIN_ROWS);
      d.version += 1;
    }).catch(() => {});
    return () => { alive = false; };
  }, [symbol]);

  // every new snapshot becomes the front row; older rows recede
  useEffect(() => {
    if (!book) return;
    const d = dataRef.current;
    d.history = [{ ts: book.ts, bids: book.bids, asks: book.asks }, ...d.history].slice(0, TERRAIN_ROWS);
    d.version += 1;
  }, [book]);

  const init = useMemo(() => (ctx) => initTerrain(ctx, dataRef), []);
  const row = market.find((r) => r.symbol === symbol);
  const bidDepth = (book?.bids || []).reduce((s, l) => s + l.qty, 0);
  const askDepth = (book?.asks || []).reduce((s, l) => s + l.qty, 0);
  const share = bidDepth + askDepth ? (bidDepth / (bidDepth + askDepth)) * 100 : 50;
  const spread = book?.asks?.[0] && book?.bids?.[0] ? book.asks[0].price - book.bids[0].price : null;

  return (
    <div className="page" data-testid="market3d-page">
      <div className="page-head">
        <div>
          <div className="eyebrow">Live liquidity landscape</div>
          <h1>Market 3D</h1>
          <p>Every second the order book becomes a new row. Height is resting size; bids rise on the left, asks on the right, and the past recedes into the distance.</p>
        </div>
        <div style={{ display: "flex", gap: 8 }} data-testid="m3d-symbols">
          {SYMBOLS.map((s) => (
            <button key={s} className={`chip ${s === symbol ? "on" : ""}`} onClick={() => setSymbol(s)} data-testid={`m3d-${s}`}>{s}</button>
          ))}
        </div>
      </div>

      <div className="card m3d">
        <ThreeCanvas init={init} testid="terrain-3d" fallback={
          <div className="fallback3d"><div><b style={{ color: "var(--text)", fontSize: 16 }}>3D view needs WebGL</b><br />Your browser or device has it turned off. The 2D order book on the Trade tab shows the same data.</div></div>
        } />
        <div className="hud-top">
          <div className="metric" style={{ minWidth: 190 }}>
            <small>{symbol} · {row?.name}</small>
            <b className="mono" style={{ fontSize: 24 }}>{row ? fmtPx(row.last_price) : "—"}</b>{" "}
            <span className={`mono ${cls(row?.change_pct)}`} style={{ fontSize: 13 }}>{row ? fmtPct(row.change_pct) : ""}</span>
          </div>
          <Badge tone={mode === "ws" ? "green" : "amber"} dot>{mode === "ws" ? "Streaming over WebSocket" : mode === "poll" ? "REST polling" : "Connecting…"}</Badge>
        </div>
        <div className="legend">
          <span><i style={{ background: "var(--up)" }} />Bids</span>
          <span><i style={{ background: "var(--down)" }} />Asks</span>
          <span><MousePointer2 size={13} style={{ verticalAlign: -2, marginRight: 6 }} />Drag to rotate · scroll to zoom</span>
        </div>
        <div className="metrics">
          <div className="metric"><small>Spread</small><b>{spread !== null ? spread.toFixed(2) : "—"}</b></div>
          <div className="metric"><small>Bid depth</small><b className="up">{fmtNum(bidDepth)}</b></div>
          <div className="metric"><small>Ask depth</small><b className="down">{fmtNum(askDepth)}</b></div>
          <div className="metric" style={{ minWidth: 150 }}>
            <small>Book imbalance</small><b data-testid="imbalance">{share.toFixed(0)}% bid</b>
            <div className="imb"><i style={{ width: `${share}%` }} /></div>
          </div>
        </div>
      </div>
    </div>
  );
}
