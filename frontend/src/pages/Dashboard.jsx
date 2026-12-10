import React, { useMemo } from "react";
import { Wallet, TrendingUp, ClipboardList, Banknote, ArrowUpRight, ArrowDownRight, Activity, Wifi, Server, ShieldCheck, Layers } from "lucide-react";
import { api } from "../api";
import { usePoll, useCountUp } from "../hooks";
import { fmtINR, fmtPx, fmtPct, signed, cls, timeAgo } from "../format";
import { Sparkline } from "../components/charts";
import { ThreeCanvas, initGlobe } from "../components/three3d";
import { Badge, Empty, Flash, Skeleton } from "../components/ui";

function Kpi({ icon: I, label, value, sub, tone, spark, testid, format = fmtINR }) {
  const shown = useCountUp(value);
  return (
    <div className="card kpi hover" data-testid={testid}>
      <div className="label">{label}<I /></div>
      <div className={`value ${tone || ""}`} data-testid={`${testid}-value`}>
        {value === null || value === undefined ? <Skeleton h={30} w={150} /> : format(shown)}
      </div>
      <div className="sub">{sub}</div>
      {spark && spark.length > 1 && <div className="spark"><Sparkline data={spark} width={150} height={44} /></div>}
    </div>
  );
}

const greeting = () => {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
};

export default function Dashboard({ user, market, summary, equityHist, setSymbol, go, latency, online }) {
  const orders = usePoll(() => api.listOrders(), 3000, []);
  const trades = usePoll(() => api.listTrades(), 3000, []);

  const activity = useMemo(() => {
    const t = (trades.data || []).slice(0, 6).map((x) => ({ k: "t" + x.id, side: x.side, title: `${x.side === "BUY" ? "Bought" : "Sold"} ${x.quantity} ${x.symbol}`, sub: `@ ${fmtPx(x.price)}`, at: x.executed_at }));
    const o = (orders.data || []).slice(0, 6).map((x) => ({ k: "o" + x.id, side: x.side, title: `${x.type} ${x.side} ${x.quantity} ${x.symbol}`, sub: x.status, at: x.created_at }));
    return [...t, ...o].sort((a, b) => new Date(b.at) - new Date(a.at)).slice(0, 7);
  }, [orders.data, trades.data]);

  const pnl = summary?.unrealized_pnl;
  const first = (user.name || user.email).split(" ")[0];

  return (
    <div className="page" data-testid="dashboard">
      <div className="card hero glow">
        <div className="hero-copy">
          <div className="eyebrow">Overview · {new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}</div>
          <h1 data-testid="welcome-heading">{greeting()}, <em>{first}</em></h1>
          <p>Your matching engine is live. Orders are matched by price-time priority and settled atomically — here's where you stand.</p>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 6 }}>
            <Badge tone="green" dot data-testid="engine-badge">Engine online</Badge>
            <Badge tone="blue">{market.length || 5} symbols quoting</Badge>
            <Badge tone="violet">{user.role === "admin" ? "Admin access" : "Trader access"}</Badge>
          </div>
          <div style={{ display: "flex", gap: 10, marginTop: 14 }}>
            <button className="btn primary" onClick={() => go("trade")} data-testid="cta-trade">Open trading terminal <ArrowUpRight /></button>
            <button className="btn" onClick={() => go("market3d")}><Layers /> Explore Market 3D</button>
          </div>
        </div>
        <div className="hero-3d">
          <ThreeCanvas init={initGlobe} testid="globe-3d" fallback={<div className="fallback3d">3D globe unavailable on this device</div>} />
          <div className="hud"><span className="dot" /> LIVE TRADE ROUTES · 12 EXCHANGES</div>
        </div>
      </div>

      <div className="grid g4" style={{ marginBottom: 16 }}>
        <Kpi testid="kpi-equity" icon={Wallet} label="Total equity" value={summary?.equity} sub={`${fmtINR(summary?.positions_value)} in positions`} spark={equityHist} />
        <Kpi testid="kpi-cash" icon={Banknote} label="Available cash" value={summary?.available} sub={`${fmtINR(summary?.cash)} total cash`} />
        <Kpi testid="kpi-pnl" icon={TrendingUp} label="Unrealized P&L" value={pnl} tone={cls(pnl)} format={(v) => signed(v)} sub={pnl > 0 ? "Positions in profit" : pnl < 0 ? "Positions under water" : "No open positions"} />
        <Kpi testid="kpi-orders" icon={ClipboardList} label="Open orders" value={summary?.open_orders} format={(v) => Math.round(v)} sub={`${summary?.trades ?? 0} trades · ${summary?.filled_orders ?? 0} filled`} />
      </div>

      <div className="grid g5" style={{ marginBottom: 16 }}>
        {(market.length ? market : Array.from({ length: 5 })).map((r, i) =>
          r ? (
            <div key={r.symbol} className="card mover hover" onClick={() => { setSymbol(r.symbol); go("trade"); }} data-testid={`mover-${r.symbol}`}>
              <div className="top">
                <div><div className="sym">{r.symbol}</div><div className="nm">{r.name}</div></div>
                {r.change_pct >= 0 ? <ArrowUpRight size={18} className="up" /> : <ArrowDownRight size={18} className="down" />}
              </div>
              <div className="px"><Flash value={r.last_price}>{fmtINR(r.last_price)}</Flash></div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginTop: 4 }}>
                <span className={`chg ${cls(r.change_pct)}`}>{fmtPct(r.change_pct)}</span>
                <Sparkline data={r.spark} width={86} height={30} />
              </div>
            </div>
          ) : <div key={i} className="card" style={{ padding: 16 }}><Skeleton h={90} /></div>
        )}
      </div>

      <div className="grid" style={{ gridTemplateColumns: "1.6fr 1fr" }}>
        <div className="card card-pad" data-testid="recent-activity">
          <div className="card-title"><h3>Recent activity</h3><Activity size={15} className="muted" /></div>
          {activity.length === 0 ? (
            <Empty icon={ClipboardList} title="No activity yet" text="Place your first order from the Trade tab and it will show up here." />
          ) : activity.map((a) => (
            <div className="feed-item" key={a.k}>
              <div className={`feed-ic ${a.side === "BUY" ? "buy" : "sell"}`}>{a.side === "BUY" ? <ArrowUpRight size={17} /> : <ArrowDownRight size={17} />}</div>
              <div className="grow"><b>{a.title}</b><span>{a.sub}</span></div>
              <span className="muted" style={{ fontSize: 12 }}>{timeAgo(a.at)}</span>
            </div>
          ))}
        </div>
        <div className="card card-pad" data-testid="system-status">
          <div className="card-title"><h3>System status</h3><Server size={15} className="muted" /></div>
          <div className="sys-row"><span><Wifi size={14} style={{ verticalAlign: -2, marginRight: 8 }} />API latency</span><b className="mono" data-testid="latency-value">{online ? `${latency ?? "—"} ms` : "offline"}</b></div>
          <div className="sys-row"><span><Activity size={14} style={{ verticalAlign: -2, marginRight: 8 }} />Matching engine</span><Badge tone={online ? "green" : "red"} dot>{online ? "Running" : "Down"}</Badge></div>
          <div className="sys-row"><span><Layers size={14} style={{ verticalAlign: -2, marginRight: 8 }} />Market feed</span><Badge tone="green" dot>1 tick / sec</Badge></div>
          <div className="sys-row"><span><ShieldCheck size={14} style={{ verticalAlign: -2, marginRight: 8 }} />Session</span><Badge tone="violet">JWT · {user.role}</Badge></div>
          <div className="sys-row"><span>Signed in as</span><span className="muted" style={{ fontSize: 12.5 }}>{user.email}</span></div>
        </div>
      </div>
    </div>
  );
}
