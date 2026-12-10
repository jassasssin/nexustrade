import React, { useState } from "react";
import { ListOrdered, ArrowLeftRight, X } from "lucide-react";
import { api } from "../api";
import { usePoll } from "../hooks";
import { fmtPx, fmtNum, timeHM } from "../format";
import { Badge, Empty, useToast } from "../components/ui";

const TONE = { OPEN: "blue", PARTIAL: "amber", FILLED: "green", CANCELLED: "gray", REJECTED: "red", PENDING: "gray" };
const FILTERS = ["ALL", "OPEN", "PARTIAL", "FILLED", "CANCELLED", "REJECTED"];

export default function Orders({ refreshSummary }) {
  const toast = useToast();
  const [tab, setTab] = useState("orders");
  const [filter, setFilter] = useState("ALL");
  const orders = usePoll(() => api.listOrders(), 1500, []);
  const trades = usePoll(() => api.listTrades(), 2000, []);

  const rows = (orders.data || []).filter((o) => filter === "ALL" || o.status === filter);

  async function cancel(id) {
    try { await api.cancelOrder(id); toast("info", "Order cancelled"); orders.refresh(); refreshSummary && refreshSummary(); }
    catch (e) { toast("error", "Could not cancel", e.message); }
  }

  return (
    <div className="page" data-testid="orders-page">
      <div className="page-head">
        <div><div className="eyebrow">Activity</div><h1>Orders &amp; trades</h1><p>Every order you've sent and every fill it produced.</p></div>
        <div className="seg" style={{ width: 280 }}>
          <button className={tab === "orders" ? "on" : ""} onClick={() => setTab("orders")} data-testid="tab-orders">Orders</button>
          <button className={tab === "trades" ? "on" : ""} onClick={() => setTab("trades")} data-testid="tab-trades">Trades</button>
        </div>
      </div>

      {tab === "orders" ? (
        <>
          <div className="tabs" data-testid="order-filters">
            {FILTERS.map((f) => <button key={f} className={`chip ${filter === f ? "on" : ""}`} onClick={() => setFilter(f)} data-testid={`filter-${f}`}>{f[0] + f.slice(1).toLowerCase()}</button>)}
          </div>
          <div className="card">
            <div className="table-wrap">
              <table className="t" data-testid="orders-table">
                <thead><tr><th>Time</th><th>Symbol</th><th>Side</th><th>Type</th><th className="num">Price</th><th>Filled</th><th>Status</th><th /></tr></thead>
                <tbody>
                  {rows.map((o) => (
                    <tr key={o.id} data-testid="order-row">
                      <td className="muted mono">{timeHM(o.created_at)}</td>
                      <td><b>{o.symbol}</b></td>
                      <td><Badge tone={o.side === "BUY" ? "green" : "red"}>{o.side}</Badge></td>
                      <td className="muted">{o.type}</td>
                      <td className="num">{o.price ? fmtPx(o.price) : "MKT"}</td>
                      <td style={{ minWidth: 150 }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                          <div className="progress" style={{ flex: 1 }}><i style={{ width: `${(o.filled_qty / o.quantity) * 100}%` }} /></div>
                          <span className="mono muted" style={{ fontSize: 12 }}>{fmtNum(o.filled_qty)}/{fmtNum(o.quantity)}</span>
                        </div>
                      </td>
                      <td><Badge tone={TONE[o.status]} dot data-testid="order-status">{o.status}</Badge></td>
                      <td>{(o.status === "OPEN" || o.status === "PARTIAL") && (
                        <div className="row-actions"><button className="btn sm danger" onClick={() => cancel(o.id)} data-testid={`cancel-order-${o.id}`}><X /> Cancel</button></div>
                      )}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {rows.length === 0 && <Empty icon={ListOrdered} title="No orders" text={filter === "ALL" ? "Orders you place will be listed here." : `No ${filter.toLowerCase()} orders.`} testid="orders-empty" />}
            </div>
          </div>
        </>
      ) : (
        <div className="card">
          <div className="table-wrap">
            <table className="t" data-testid="trades-table">
              <thead><tr><th>Time</th><th>Symbol</th><th>Side</th><th className="num">Price</th><th className="num">Quantity</th><th className="num">Value</th></tr></thead>
              <tbody>
                {(trades.data || []).map((t) => (
                  <tr key={t.id}>
                    <td className="muted mono">{timeHM(t.executed_at)}</td>
                    <td><b>{t.symbol}</b></td>
                    <td><Badge tone={t.side === "BUY" ? "green" : "red"}>{t.side}</Badge></td>
                    <td className="num">{fmtPx(t.price)}</td>
                    <td className="num">{fmtNum(t.quantity)}</td>
                    <td className="num">{fmtPx(t.price * t.quantity)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(trades.data || []).length === 0 && <Empty icon={ArrowLeftRight} title="No trades yet" text="Fills from your orders will show up here." />}
          </div>
        </div>
      )}
    </div>
  );
}
