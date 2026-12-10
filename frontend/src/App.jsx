import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  LayoutDashboard, CandlestickChart, Box, PieChart, ListOrdered, Users, LogOut, TrendingUp,
} from "lucide-react";
import { api, session } from "./api";
import { usePoll } from "./hooks";
import { fmtINR, fmtPct, fmtPx, cls } from "./format";
import { ToastProvider, Avatar, Badge } from "./components/ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Trade from "./pages/Trade";
import Market3D from "./pages/Market3D";
import Portfolio from "./pages/Portfolio";
import Orders from "./pages/Orders";
import Employees from "./pages/Employees";

const NAV = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "trade", label: "Trade", icon: CandlestickChart },
  { id: "market3d", label: "Market 3D", icon: Box },
  { id: "portfolio", label: "Portfolio", icon: PieChart },
  { id: "orders", label: "Orders", icon: ListOrdered },
  { id: "employees", label: "Employees", icon: Users, admin: true },
];

const routeFromHash = () => {
  const id = window.location.hash.replace(/^#\/?/, "");
  return NAV.some((n) => n.id === id) ? id : "dashboard";
};

function Shell({ user, onLogout }) {
  const [route, setRoute] = useState(routeFromHash());
  const [symbol, setSymbol] = useState("AAPL");
  const [latency, setLatency] = useState(null);
  const [online, setOnline] = useState(true);
  const [equityHist, setEquityHist] = useState([]);

  useEffect(() => {
    const onHash = () => setRoute(routeFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  const go = useCallback((id) => { window.location.hash = `#/${id}`; }, []);

  const market = usePoll(() => api.overview(), 1000, []);
  const summary = usePoll(() => api.summary(), 2000, []);

  // latency probe doubles as the "LIVE / OFFLINE" indicator
  useEffect(() => {
    let alive = true;
    const ping = async () => {
      const t0 = performance.now();
      try { await api.health(); if (alive) { setLatency(Math.round(performance.now() - t0)); setOnline(true); } }
      catch { if (alive) setOnline(false); }
    };
    ping();
    const id = setInterval(ping, 4000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const lastEquity = useRef(null);
  useEffect(() => {
    const eq = summary.data?.equity;
    if (eq === undefined || eq === lastEquity.current) return;
    lastEquity.current = eq;
    setEquityHist((h) => [...h.slice(-59), eq]);
  }, [summary.data]);

  const rows = market.data || [];
  const isAdmin = user.role === "admin";
  const current = route === "employees" && !isAdmin ? "employees" : route;
  const shared = { user, market: rows, summary: summary.data, refreshSummary: summary.refresh, symbol, setSymbol, go };

  const tapeRows = rows.length ? [...rows, ...rows] : [];

  return (
    <div className="shell" data-testid="app-shell">
      <header className="topbar">
        <a className="brand" href="#/dashboard">
          <div className="brand-mark"><TrendingUp size={21} strokeWidth={2.6} /></div>
          <div>
            <div className="brand-name">NEXUS<b>TRADE</b></div>
            <div className="brand-sub">MATCHING ENGINE V2</div>
          </div>
        </a>

        <nav className="nav" data-testid="main-nav">
          {NAV.filter((n) => !n.admin || isAdmin).map(({ id, label, icon: I }) => (
            <button key={id} className={current === id ? "active" : ""} onClick={() => go(id)} data-testid={`nav-${id}`}>
              <I /> {label}
            </button>
          ))}
        </nav>

        <div className="topbar-right">
          <div className="status-pill" data-testid="live-status">
            <span className={`dot ${online ? "" : "off"}`} />
            {online ? <>LIVE · {latency ?? "—"} ms</> : "OFFLINE"}
          </div>
          <div className="power">
            <small>BUYING POWER</small>
            <b data-testid="buying-power">{fmtINR(summary.data?.available)}</b>
          </div>
          <div className="user-chip" data-testid="user-chip">
            <Avatar name={user.name || user.email} />
            <div className="who">
              <b data-testid="user-name">{user.name || user.email}</b>
              <span data-testid="user-role">{user.role}</span>
            </div>
            <button className="icon-btn" onClick={onLogout} title="Sign out" aria-label="Sign out" data-testid="logout-btn">
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </header>

      <div className="tape" aria-hidden="true">
        <div className="tape-track">
          {tapeRows.map((r, i) => (
            <span className="tape-item" key={r.symbol + i}>
              <b>{r.symbol}</b>
              <span className="mono">{fmtPx(r.last_price)}</span>
              <span className={`mono ${cls(r.change_pct)}`}>{r.change_pct > 0 ? "▲" : r.change_pct < 0 ? "▼" : "•"} {fmtPct(r.change_pct)}</span>
            </span>
          ))}
        </div>
      </div>

      <main key={current}>
        {current === "dashboard" && <Dashboard {...shared} equityHist={equityHist} latency={latency} online={online} />}
        {current === "trade" && <Trade {...shared} />}
        {current === "market3d" && <Market3D {...shared} />}
        {current === "portfolio" && <Portfolio {...shared} />}
        {current === "orders" && <Orders {...shared} />}
        {current === "employees" && <Employees {...shared} />}
      </main>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(() => (session.token ? session.user : null));

  useEffect(() => {
    const out = () => setUser(null);
    window.addEventListener("nexus:unauthorized", out);
    return () => window.removeEventListener("nexus:unauthorized", out);
  }, []);

  const logout = () => { session.clear(); window.location.hash = ""; setUser(null); };

  return (
    <ToastProvider>
      <div className="app-bg" />
      {user ? <Shell user={user} onLogout={logout} /> : <Login onLogin={setUser} />}
    </ToastProvider>
  );
}
