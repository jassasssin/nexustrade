"""
End-to-end smoke test for every endpoint in the documented API design,
run via FastAPI's TestClient (in-process, no real network needed).
"""
import sys
import os

sys.path.insert(0, ".")
os.environ["NEXUS_BCRYPT_ROUNDS"] = "4"   # fast hashing for tests
os.environ["DATABASE_URL"] = "sqlite:///./api_test.db"
if os.path.exists("./api_test.db"):
    os.remove("./api_test.db")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
HEADERS = {}  # filled with a real Bearer token right after the lifespan starts (see login below)


def check(label, condition):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}")
    if not condition:
        raise SystemExit(1)


print("="*70)
print("API SMOKE TEST — every endpoint from the documented API design")
print("="*70)

with client:
    _login = client.post("/api/v1/auth/login", json={"email": "trader@nexustrade.com", "password": "Trader@123"})
    assert _login.status_code == 200, _login.text
    HEADERS.update({"Authorization": "Bearer " + _login.json()["access_token"]})
    # Health
    r = client.get("/health")
    check("GET /health -> 200", r.status_code == 200)

    # Market data
    r = client.get("/api/v1/market/symbols")
    check("GET /api/v1/market/symbols -> 200", r.status_code == 200)
    symbols = r.json()["symbols"]
    check("symbols include AAPL", "AAPL" in symbols)

    r = client.get("/api/v1/market/orderbook/AAPL")
    check("GET /api/v1/market/orderbook/AAPL -> 200", r.status_code == 200)
    book = r.json()
    check("orderbook has bids and asks", len(book["bids"]) > 0 and len(book["asks"]) > 0)

    r = client.get("/api/v1/market/ticker/AAPL")
    check("GET /api/v1/market/ticker/AAPL -> 200", r.status_code == 200)

    # Balance before any orders
    r = client.get("/api/v1/users/me/balance", headers=HEADERS)
    check("GET /api/v1/users/me/balance -> 200", r.status_code == 200)
    starting_balance = r.json()["cash_balance"]
    print(f"       starting balance: {starting_balance}")

    # Place a market BUY order -> should match against seeded asks immediately
    r = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "AAPL", "side": "BUY", "type": "MARKET", "quantity": 10,
    })
    check("POST /api/v1/orders (MARKET BUY) -> 201", r.status_code == 201)
    order = r.json()
    check("order status is FILLED or PARTIAL", order["status"] in ("FILLED", "PARTIAL"))
    print(f"       order: {order['id']} status={order['status']} filled={order['filled_qty']}/{order['quantity']}")

    order_id = order["id"]

    # Fetch that order back
    r = client.get(f"/api/v1/orders/{order_id}", headers=HEADERS)
    check("GET /api/v1/orders/{id} -> 200", r.status_code == 200)

    # List orders
    r = client.get("/api/v1/orders?symbol=AAPL", headers=HEADERS)
    check("GET /api/v1/orders?symbol=AAPL -> 200", r.status_code == 200)
    check("order list contains our order", any(o["id"] == order_id for o in r.json()))

    # Balance should have decreased
    r = client.get("/api/v1/users/me/balance", headers=HEADERS)
    new_balance = r.json()["cash_balance"]
    check("balance decreased after BUY fill", new_balance < starting_balance)
    print(f"       new balance: {new_balance}")

    # Portfolio should now show AAPL
    r = client.get("/api/v1/users/me/portfolio", headers=HEADERS)
    check("GET /api/v1/users/me/portfolio -> 200", r.status_code == 200)
    positions = r.json()
    check("portfolio contains AAPL", any(p["symbol"] == "AAPL" for p in positions))

    # Trades should show the executed trade
    r = client.get("/api/v1/trades?symbol=AAPL", headers=HEADERS)
    check("GET /api/v1/trades?symbol=AAPL -> 200", r.status_code == 200)
    check("trade history is non-empty", len(r.json()) > 0)

    # Place a LIMIT order far from market -> should rest as OPEN, not fill
    r = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "AAPL", "side": "BUY", "type": "LIMIT", "price": 1.00, "quantity": 5,
    })
    check("POST /api/v1/orders (resting LIMIT) -> 201", r.status_code == 201)
    resting_order = r.json()
    check("resting order status is OPEN", resting_order["status"] == "OPEN")

    # Cancel it
    r = client.delete(f"/api/v1/orders/{resting_order['id']}", headers=HEADERS)
    check("DELETE /api/v1/orders/{id} -> 200", r.status_code == 200)
    check("cancelled order status is CANCELLED", r.json()["status"] == "CANCELLED")

    # Idempotency: same key twice should return the same order id
    r1 = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "MSFT", "side": "BUY", "type": "LIMIT", "price": 1.00, "quantity": 3,
        "idempotency_key": "demo-idem-key-1",
    })
    r2 = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "MSFT", "side": "BUY", "type": "LIMIT", "price": 1.00, "quantity": 3,
        "idempotency_key": "demo-idem-key-1",
    })
    check("idempotent replay returns same order id", r1.json()["id"] == r2.json()["id"])

    # Insufficient funds rejection
    r = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "NVDA", "side": "BUY", "type": "LIMIT", "price": 900.00, "quantity": 999999,
    })
    check("oversized order rejected with 422", r.status_code == 422)

    # Unknown symbol rejection
    r = client.post("/api/v1/orders", headers=HEADERS, json={
        "symbol": "FAKE", "side": "BUY", "type": "LIMIT", "price": 10.00, "quantity": 1,
    })
    check("unknown symbol rejected with 400", r.status_code == 400)

print("\n" + "="*70)
print("ALL API ENDPOINTS VERIFIED WORKING END-TO-END")
print("="*70)

os.remove("./api_test.db")
for ext in ("-wal", "-shm"):
    p = f"./api_test.db{ext}"
    if os.path.exists(p):
        os.remove(p)
