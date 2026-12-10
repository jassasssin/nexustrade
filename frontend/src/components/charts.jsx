import React, { useMemo, useRef, useState } from "react";
import { useSize } from "../hooks";
import { fmtPx, fmtNum } from "../format";

/* ── sparkline ───────────────────────────────────────────── */
export function Sparkline({ data = [], width = 90, height = 30, color, fill = true }) {
  if (data.length < 2) return <svg width={width} height={height} />;
  const min = Math.min(...data), max = Math.max(...data);
  const span = max - min || 1;
  const pts = data.map((v, i) => [(i / (data.length - 1)) * width, height - 3 - ((v - min) / span) * (height - 6)]);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const up = data[data.length - 1] >= data[0];
  const c = color || (up ? "var(--up)" : "var(--down)");
  const id = useMemo(() => "sg" + Math.random().toString(36).slice(2, 8), []);
  const last = pts[pts.length - 1];
  return (
    <svg width={width} height={height} style={{ overflow: "visible" }}>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={c} stopOpacity=".35" /><stop offset="100%" stopColor={c} stopOpacity="0" />
        </linearGradient>
      </defs>
      {fill && <path d={`${line} L${width},${height} L0,${height} Z`} fill={`url(#${id})`} />}
      <path d={line} fill="none" stroke={c} strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={last[0]} cy={last[1]} r="2.6" fill={c}><animate attributeName="r" values="2.6;4.4;2.6" dur="2s" repeatCount="indefinite" /></circle>
    </svg>
  );
}

/* ── candlestick chart with volume + crosshair ───────────── */
export function CandleChart({ candles = [], height = 340 }) {
  const wrap = useRef(null);
  const { w } = useSize(wrap);
  const [hover, setHover] = useState(null);
  const W = Math.max(320, w || 600);
  const padR = 62, padT = 14, padB = 22;
  const volH = 52;
  const plotH = height - padT - padB - volH - 10;
  const plotW = W - padR - 10;

  const calc = useMemo(() => {
    if (!candles.length) return null;
    const hi = Math.max(...candles.map((c) => c.h)), lo = Math.min(...candles.map((c) => c.l));
    const pad = (hi - lo) * 0.08 || 1;
    const max = hi + pad, min = lo - pad;
    const vmax = Math.max(...candles.map((c) => c.v), 1);
    return { max, min, vmax };
  }, [candles]);

  if (!calc) return <div ref={wrap} style={{ height }} className="skeleton" />;

  const { max, min, vmax } = calc;
  const slot = plotW / candles.length;
  const bw = Math.max(2, slot * 0.62);
  const y = (p) => padT + ((max - p) / (max - min)) * plotH;
  const last = candles[candles.length - 1];
  const up = last.c >= candles[0].o;
  const ticks = Array.from({ length: 5 }, (_, i) => min + ((max - min) * i) / 4);

  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.min(candles.length - 1, Math.max(0, Math.floor((e.clientX - r.left) / slot)));
    setHover(i);
  };
  const hc = hover !== null ? candles[hover] : last;
  const time = (t) => new Date(t * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  return (
    <div ref={wrap} className="chart-box">
      <div className="chart-tip">
        <span>{time(hc.t)}</span>
        <span>O <b>{fmtPx(hc.o)}</b></span><span>H <b>{fmtPx(hc.h)}</b></span>
        <span>L <b>{fmtPx(hc.l)}</b></span><span>C <b className={hc.c >= hc.o ? "up" : "down"}>{fmtPx(hc.c)}</b></span>
        <span>Vol <b>{fmtNum(hc.v)}</b></span>
      </div>
      <svg width={W} height={height} onMouseMove={onMove} onMouseLeave={() => setHover(null)} data-testid="candle-chart">
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1="0" x2={plotW} y1={y(t)} y2={y(t)} stroke="rgba(255,255,255,.055)" />
            <text x={plotW + 8} y={y(t) + 4} fill="#6f7d99" fontSize="10.5" fontFamily="var(--mono)">{fmtPx(t)}</text>
          </g>
        ))}
        {candles.map((c, i) => {
          const x = i * slot + slot / 2;
          const bull = c.c >= c.o;
          const col = bull ? "#2de2c0" : "#ff5c7c";
          const top = y(Math.max(c.o, c.c)), bot = y(Math.min(c.o, c.c));
          const vh = (c.v / vmax) * volH;
          return (
            <g key={c.t} opacity={hover !== null && hover !== i ? 0.55 : 1}>
              <line x1={x} x2={x} y1={y(c.h)} y2={y(c.l)} stroke={col} strokeWidth="1.2" />
              <rect x={x - bw / 2} y={top} width={bw} height={Math.max(1.5, bot - top)} rx="1.5" fill={col} />
              <rect x={x - bw / 2} y={height - padB - vh} width={bw} height={vh} rx="1" fill={col} opacity=".28" />
            </g>
          );
        })}
        <line x1="0" x2={plotW} y1={y(last.c)} y2={y(last.c)} stroke={up ? "#2de2c0" : "#ff5c7c"} strokeDasharray="4 4" opacity=".75" />
        <g transform={`translate(${plotW + 2},${y(last.c) - 10})`}>
          <rect width="58" height="20" rx="5" fill={up ? "#2de2c0" : "#ff5c7c"} />
          <text x="29" y="14" textAnchor="middle" fontSize="11" fontWeight="700" fill="#03141c" fontFamily="var(--mono)">{fmtPx(last.c)}</text>
        </g>
        {hover !== null && (
          <line x1={hover * slot + slot / 2} x2={hover * slot + slot / 2} y1={padT} y2={height - padB} stroke="rgba(255,255,255,.28)" strokeDasharray="3 3" />
        )}
      </svg>
    </div>
  );
}

/* ── cumulative market-depth chart ───────────────────────── */
export function DepthChart({ bids = [], asks = [], height = 200 }) {
  const wrap = useRef(null);
  const { w } = useSize(wrap);
  const W = Math.max(260, w || 400);
  const cum = (levels) => { let s = 0; return levels.map((l) => ({ p: l.price, q: (s += l.qty) })); };
  const B = cum(bids), A = cum(asks);
  if (!B.length || !A.length) return <div ref={wrap} style={{ height }} className="skeleton" />;
  const pmin = B[B.length - 1].p, pmax = A[A.length - 1].p;
  const qmax = Math.max(B[B.length - 1].q, A[A.length - 1].q);
  const x = (p) => ((p - pmin) / (pmax - pmin || 1)) * W;
  const yy = (q) => height - 18 - (q / qmax) * (height - 36);
  const step = (pts, side) => {
    let d = "";
    pts.forEach((pt, i) => {
      const px = x(pt.p), py = yy(pt.q);
      d += i === 0 ? `M${px},${yy(0)} L${px},${py}` : ` L${px},${yy(pts[i - 1].q)} L${px},${py}`;
    });
    const edge = side === "bid" ? x(pmin) : x(pmax);
    return `${d} L${edge},${yy(pts[pts.length - 1].q)} L${edge},${yy(0)} Z`;
  };
  return (
    <div ref={wrap} className="chart-box">
      <svg width={W} height={height} data-testid="depth-chart">
        <defs>
          <linearGradient id="gb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2de2c0" stopOpacity=".55" /><stop offset="1" stopColor="#2de2c0" stopOpacity=".02" /></linearGradient>
          <linearGradient id="ga" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ff5c7c" stopOpacity=".55" /><stop offset="1" stopColor="#ff5c7c" stopOpacity=".02" /></linearGradient>
        </defs>
        <path d={step(B, "bid")} fill="url(#gb)" stroke="#2de2c0" strokeWidth="1.5" />
        <path d={step(A, "ask")} fill="url(#ga)" stroke="#ff5c7c" strokeWidth="1.5" />
        <text x="6" y={height - 3} fill="#6f7d99" fontSize="10.5" fontFamily="var(--mono)">{fmtPx(pmin)}</text>
        <text x={W - 6} y={height - 3} textAnchor="end" fill="#6f7d99" fontSize="10.5" fontFamily="var(--mono)">{fmtPx(pmax)}</text>
      </svg>
    </div>
  );
}

/* ── donut ───────────────────────────────────────────────── */
export function Donut({ slices = [], size = 190, centerTop, centerBottom }) {
  const total = slices.reduce((a, s) => a + s.value, 0) || 1;
  const r = size / 2 - 16, C = 2 * Math.PI * r;
  let acc = 0;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} data-testid="allocation-donut">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(255,255,255,.06)" strokeWidth="18" />
      {slices.map((s) => {
        const len = (s.value / total) * C;
        const el = (
          <circle key={s.label} cx={size / 2} cy={size / 2} r={r} fill="none" stroke={s.color} strokeWidth="18"
            strokeDasharray={`${Math.max(0, len - 3)} ${C}`} strokeDashoffset={-acc} strokeLinecap="round"
            transform={`rotate(-90 ${size / 2} ${size / 2})`} style={{ transition: "stroke-dasharray .8s cubic-bezier(.2,.8,.2,1)" }} />
        );
        acc += len;
        return el;
      })}
      <text x="50%" y="47%" textAnchor="middle" fill="#7b8aa8" fontSize="10.5" letterSpacing="1.5" fontFamily="var(--mono)">{centerTop}</text>
      <text x="50%" y="58%" textAnchor="middle" fill="#e9f0ff" fontSize="19" fontWeight="700" fontFamily="var(--mono)">{centerBottom}</text>
    </svg>
  );
}
