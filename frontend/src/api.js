/**
 * Thin REST client for the NexusTrade FastAPI backend.
 * Set API_BASE to wherever you run `uvicorn app.main:app` (default localhost:8000).
 * Every call sends X-User-Email so the backend can identify/create the demo user
 * without full JWT auth (see app/main.py get_current_user for the production note).
 */
const API_BASE = (typeof window !== "undefined" && window.__NEXUSTRADE_API__) || "http://localhost:8000";
const USER_EMAIL = "jason@nexustrade.dev";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-User-Email": USER_EMAIL,
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    const err = new Error(body.detail || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export const api = {
  health: () => request("/health"),

  placeOrder: (order) =>
    request("/api/v1/orders", {
      method: "POST",
      body: JSON.stringify({
        symbol: order.symbol,
        side: order.side,
        type: order.type,
        price: order.type === "LIMIT" ? order.price : null,
        quantity: order.qty,
        idempotency_key: order.idempotencyKey,
      }),
    }),

  getOrder: (id) => request(`/api/v1/orders/${id}`),

  listOrders: (symbol) => request(`/api/v1/orders${symbol ? `?symbol=${symbol}` : ""}`),

  cancelOrder: (id) => request(`/api/v1/orders/${id}`, { method: "DELETE" }),

  listTrades: (symbol) => request(`/api/v1/trades${symbol ? `?symbol=${symbol}` : ""}`),

  getOrderBook: (symbol) => request(`/api/v1/market/orderbook/${symbol}`),

  getTicker: (symbol) => request(`/api/v1/market/ticker/${symbol}`),

  listSymbols: () => request("/api/v1/market/symbols"),

  getPortfolio: () => request("/api/v1/users/me/portfolio"),

  getBalance: () => request("/api/v1/users/me/balance"),

  streamUrl: (symbol) => `${API_BASE.replace(/^http/, "ws")}/stream/${symbol}`,
};

export function genIdempotencyKey() {
  return `client-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
