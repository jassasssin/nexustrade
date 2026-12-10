const inr = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const inr0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export const fmtINR = (n, dp = 2) =>
  n === null || n === undefined || Number.isNaN(n) ? "—" : "₹" + (dp === 0 ? inr0.format(n) : inr.format(n));
export const fmtNum = (n) => (n === null || n === undefined ? "—" : inr0.format(n));
export const fmtPx = (n) => (n === null || n === undefined ? "—" : inr.format(n));
export const fmtPct = (n) => (n === null || n === undefined ? "—" : `${n > 0 ? "+" : ""}${n.toFixed(2)}%`);
export const signed = (n, dp = 2) => (n > 0 ? "+" : n < 0 ? "−" : "") + "₹" + inr.format(Math.abs(n)).replace(/\.00$/, dp === 0 ? "" : ".00");
export const cls = (n) => (n > 0 ? "up" : n < 0 ? "down" : "muted");
export const initials = (name = "") =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "?";
export const timeHM = (iso) => {
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z");
  return d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
};
export const timeAgo = (iso) => {
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z");
  const s = Math.max(0, (Date.now() - d.getTime()) / 1000);
  if (s < 60) return `${Math.floor(s)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
};
export const fmtDate = (iso) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });

const PALETTE = ["#4cc9f0", "#2de2c0", "#8b7bff", "#ffb547", "#ff7aa8", "#7ee081", "#f4a261", "#6ea8fe"];
export const colorFor = (s = "") => PALETTE[[...s].reduce((a, c) => a + c.charCodeAt(0), 0) % PALETTE.length];
