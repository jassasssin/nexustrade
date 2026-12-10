import React from "react";
import { Briefcase } from "lucide-react";
import { api } from "../api";
import { usePoll } from "../hooks";
import { fmtINR, fmtPx, fmtNum, signed, cls, colorFor } from "../format";
import { Donut } from "../components/charts";
import { Empty, Flash } from "../components/ui";

export default function Portfolio({ summary, setSymbol, go }) {
  const pf = usePoll(() => api.getPortfolio(), 1500, []);
  const rows = pf.data || [];
  const slices = [
    { label: "Cash", value: summary?.cash || 0, color: "#3a4a6b" },
    ...rows.map((r) => ({ label: r.symbol, value: r.market_value, color: colorFor(r.symbol) })),
  ].filter((s) => s.value > 0);
  const total = summary?.equity || 1;
  const pnl = summary?.unrealized_pnl || 0;

  return (
    <div className="page" data-testid="portfolio-page">
      <div className="page-head">
        <div><div className="eyebrow">Holdings</div><h1>Portfolio</h1><p>What you own, what it's worth right now, and how it's performing.</p></div>
        <div style={{ textAlign: "right" }}>
          <div className="muted" style={{ fontSize: 11, letterSpacing: 1.5 }}>UNREALIZED P&L</div>
          <div className={`mono ${cls(pnl)}`} style={{ fontSize: 28, fontWeight: 700 }} data-testid="portfolio-pnl">{signed(pnl)}</div>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "320px 1fr" }}>
        <div className="card card-pad" style={{ display: "grid", justifyItems: "center", gap: 18 }}>
          <div className="card-title" style={{ width: "100%" }}><h3>Allocation</h3></div>
          <Donut slices={slices} centerTop="EQUITY" centerBottom={fmtINR(summary?.equity, 0)} />
          <div className="donut-legend" style={{ width: "100%" }}>
            {slices.map((s) => (
              <div key={s.label}><i style={{ background: s.color }} />{s.label}<span>{((s.value / total) * 100).toFixed(1)}%</span></div>
            ))}
          </div>
        </div>

        <div className="card">
          <div className="table-wrap">
            <table className="t" data-testid="positions-table">
              <thead><tr><th>Symbol</th><th className="num">Qty</th><th className="num">Avg cost</th><th className="num">Price</th><th className="num">Value</th><th className="num">P&L</th><th className="num">Return</th></tr></thead>
              <tbody>
                {rows.map((r) => {
                  const ret = ((r.current_price - r.avg_cost) / r.avg_cost) * 100;
                  return (
                    <tr key={r.symbol} onClick={() => { setSymbol(r.symbol); go("trade"); }} style={{ cursor: "pointer" }} data-testid={`position-${r.symbol}`}>
                      <td><b>{r.symbol}</b></td>
                      <td className="num">{fmtNum(r.quantity)}</td>
                      <td className="num">{fmtPx(r.avg_cost)}</td>
                      <td className="num"><Flash value={r.current_price}>{fmtPx(r.current_price)}</Flash></td>
                      <td className="num">{fmtINR(r.market_value)}</td>
                      <td className={`num ${cls(r.unrealized_pnl)}`}>{signed(r.unrealized_pnl)}</td>
                      <td className={`num ${cls(ret)}`}>{ret > 0 ? "+" : ""}{ret.toFixed(2)}%</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {rows.length === 0 && <Empty icon={Briefcase} title="No positions yet" text="Buy a stock on the Trade tab and it will appear here." testid="positions-empty" />}
          </div>
        </div>
      </div>
    </div>
  );
}
