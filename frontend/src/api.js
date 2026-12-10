/**
 * REST client for the NexusTrade FastAPI backend.
 *
 * - API base: window.__NEXUSTRADE_API__  >  VITE_API_BASE  >  same origin (production build, served by
 *   the backend itself)  >  http://localhost:8000 (Vite dev server)
 * - Auth: JWT from POST /api/v1/auth/login is kept in localStorage and sent as
 *   `Authorization: Bearer <token>`. A 401 on any authenticated call clears the
 *   session and fires "nexus:unauthorized" so the app drops back to the login page.
 */
export const API_BASE =
  (typeof window !== "undefined" && window.__NEXUSTRADE_API__) ||
  import.meta.env.VITE_API_BASE ||
  (import.meta.env.PROD ? "" : "http://localhost:8000");

const TOKEN_KEY = "nexustrade.token";
const USER_KEY = "nexustrade.user";

export const session = {
  get token() { return localStorage.getItem(TOKEN_KEY); },
  get user() {
    try { return JSON.parse(localStorage.getItem(USER_KEY)); } catch { return null; }
  },
  save(token, user) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

/** FastAPI returns `detail` as a string, or as a list of validation errors. */
function errorMessage(body, status) {
  const d = body && body.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length) {
    return d.map((e) => String(e.msg || "").replace(/^Value error, /, "")).filter(Boolean).join("; ");
  }
  return `Request failed (${status})`;
}

async function request(path, { auth = true, ...options } = {}) {
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(auth && session.token ? { Authorization: `Bearer ${session.token}` } : {}),
        ...(options.headers || {}),
      },
    });
  } catch {
    const err = new Error("Cannot reach the NexusTrade server. Is the backend running?");
    err.status = 0;
    throw err;
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    if (res.status === 401 && auth) {
      session.clear();
      window.dispatchEvent(new Event("nexus:unauthorized"));
    }
    const err = new Error(errorMessage(body, res.status));
    err.status = res.status;
    throw err;
  }
  return res.json();
}

const json = (method, body) => ({ method, body: JSON.stringify(body) });
const qs = (params) => {
  const s = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ""));
  return s.toString() ? `?${s}` : "";
};

export const api = {
  health: () => request("/health", { auth: false }),

  // auth
  register: (name, email, password) => request("/api/v1/auth/register", { auth: false, ...json("POST", { name, email, password }) }),
  login: (email, password) => request("/api/v1/auth/login", { auth: false, ...json("POST", { email, password }) }),
  me: () => request("/api/v1/auth/me"),

  // trading
  placeOrder: (o) =>
    request("/api/v1/orders", json("POST", {
      symbol: o.symbol, side: o.side, type: o.type,
      price: o.type === "LIMIT" ? o.price : null,
      quantity: o.qty, idempotency_key: o.idempotencyKey,
    })),
  getOrder: (id) => request(`/api/v1/orders/${id}`),
  listOrders: (symbol, status) => request(`/api/v1/orders${qs({ symbol, status })}`),
  cancelOrder: (id) => request(`/api/v1/orders/${id}`, { method: "DELETE" }),
  listTrades: (symbol) => request(`/api/v1/trades${qs({ symbol })}`),

  // market data (public)
  getOrderBook: (symbol) => request(`/api/v1/market/orderbook/${symbol}`, { auth: false }),
  getTicker: (symbol) => request(`/api/v1/market/ticker/${symbol}`, { auth: false }),
  listSymbols: () => request("/api/v1/market/symbols", { auth: false }),
  overview: () => request("/api/v1/market/overview", { auth: false }),
  history: (symbol, limit = 90) => request(`/api/v1/market/history/${symbol}?limit=${limit}`, { auth: false }),
  bookHistory: (symbol, limit = 34) => request(`/api/v1/market/book-history/${symbol}?limit=${limit}`, { auth: false }),
  tape: (symbol, limit = 25) => request(`/api/v1/market/tape/${symbol}?limit=${limit}`, { auth: false }),

  // account
  getPortfolio: () => request("/api/v1/users/me/portfolio"),
  getBalance: () => request("/api/v1/users/me/balance"),
  summary: () => request("/api/v1/dashboard/summary"),

  // staff directory (admin)
  listEmployees: (search, desk, status) => request(`/api/v1/employees${qs({ search, desk, status })}`),
  employeeStats: () => request("/api/v1/employees/stats"),
  addEmployee: (e) => request("/api/v1/employees", json("POST", e)),
  updateEmployee: (id, e) => request(`/api/v1/employees/${id}`, json("PATCH", e)),
  deleteEmployee: (id) => request(`/api/v1/employees/${id}`, { method: "DELETE" }),

  streamUrl: (symbol) => `${(API_BASE || window.location.origin).replace(/^http/, "ws")}/stream/${symbol}`,
};

export function genIdempotencyKey() {
  return `client-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
