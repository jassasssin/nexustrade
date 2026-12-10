"""
Simulates the exact sequence of calls the React frontend (src/api.js) makes,
to prove frontend <-> backend contract compatibility end-to-end without needing
two real long-lived processes + real network sockets in this sandbox.
"""
import sys, os
sys.path.insert(0, ".")
os.environ["NEXUS_BCRYPT_ROUNDS"] = "4"   # fast hashing for tests
os.environ["DATABASE_URL"] = "sqlite:///./integration_test.db"
if os.path.exists("./integration_test.db"):
    os.remove("./integration_test.db")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
HEADERS = {}  # filled with a real Bearer token right after the lifespan starts (see login below)

def check(label, cond):
    print(f"[{'PASS' if cond else 'FAIL'}] {label}")
    if not cond:
        raise SystemExit(1)

print("Simulating frontend poll cycle + order placement, exactly as src/api.js calls them:\n")

with client:
    _login = client.post("/api/v1/auth/login", json={"email": "trader@nexustrade.com", "password": "Trader@123"})
    assert _login.status_code == 200, _login.text
    HEADERS.update({"Authorization": "Bearer " + _login.json()["access_token"]})
    # Frontend poll #1: health check (api.health())
    r = client.get("/health")
    check("api.health()", r.status_code == 200)

    # Frontend poll #2: ticker for each symbol (api.getTicker(sym) x5)
    for sym in ["AAPL", "TSLA", "GOOGL", "MSFT", "NVDA"]:
        r = client.get(f"/api/v1/market/ticker/{sym}")
        check(f"api.getTicker('{sym}')", r.status_code == 200 and "last_price" in r.json())

    # Frontend poll #3: order book for selected symbol (api.getOrderBook('AAPL'))
    r = client.get("/api/v1/market/orderbook/AAPL")
    check("api.getOrderBook('AAPL')", r.status_code == 200)

    # Frontend poll #4: account refresh (api.getBalance + getPortfolio + listTrades + listOrders)
    r = client.get("/api/v1/users/me/balance", headers=HEADERS)
    check("api.getBalance()", r.status_code == 200)
    r = client.get("/api/v1/users/me/portfolio", headers=HEADERS)
    check("api.getPortfolio()", r.status_code == 200)
    r = client.get("/api/v1/trades", headers=HEADERS)
    check("api.listTrades()", r.status_code == 200)
    r = client.get("/api/v1/orders", headers=HEADERS)
    check("api.listOrders()", r.status_code == 200)

    # Frontend action: handleOrder() -> api.placeOrder({ side, type, price, qty, symbol, idempotencyKey })
    r = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "AAPL", "side": "BUY", "type": "MARKET", "quantity": 5,
        "idempotency_key": "client-173-abcde123",
    })
    check("api.placeOrder() MARKET BUY", r.status_code == 201)
    order = r.json()
    check("response shape matches OrderOut (frontend reads .status, .filled_qty, .symbol, .id)",
          all(k in order for k in ("id", "status", "filled_qty", "quantity", "symbol")))

    # Frontend action: handleCancel() -> api.cancelOrder(id) on a resting order
    r = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "AAPL", "side": "BUY", "type": "LIMIT", "price": 1.0, "quantity": 1,
    })
    resting_id = r.json()["id"]
    r = client.delete(f"/api/v1/orders/{resting_id}", headers=HEADERS)
    check("api.cancelOrder()", r.status_code == 200 and r.json()["status"] == "CANCELLED")

print("\nAll calls the frontend actually makes succeed against the real backend.")
print("Frontend <-> backend contract verified compatible.")

os.remove("./integration_test.db")
for ext in ("-wal", "-shm"):
    p = f"./integration_test.db{ext}"
    if os.path.exists(p):
        os.remove(p)
