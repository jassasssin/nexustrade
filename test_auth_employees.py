"""
Backend tests for the v2 features: JWT login, role-based access, the staff directory
(add / search / update / delete + validation), the market simulator (book never
crossed) and the resting-order status fix.

Run:  python3 test_auth_employees.py
"""
import os
import sys

sys.path.insert(0, ".")
os.environ["NEXUS_BCRYPT_ROUNDS"] = "4"
os.environ["DATABASE_URL"] = "sqlite:///./auth_test.db"
for f in ("./auth_test.db", "./auth_test.db-wal", "./auth_test.db-shm"):
    if os.path.exists(f):
        os.remove(f)

from fastapi.testclient import TestClient
from app.main import app
from app import market_data, models, execution
from app.matching_engine import engine

client = TestClient(app)
failures = 0


def check(label, cond):
    global failures
    print(f"[{'PASS' if cond else 'FAIL'}] {label}")
    if not cond:
        failures += 1


def login(email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def bearer(r):
    return {"Authorization": "Bearer " + r.json()["access_token"]}


with client:
    print("── Authentication ─────────────────────────────────────────")
    r = login("admin@nexustrade.com", "Admin@123")
    check("valid admin login -> 200 + token", r.status_code == 200 and "access_token" in r.json())
    check("login response carries user name + role", r.json()["user"]["role"] == "admin" and r.json()["user"]["name"])
    admin = bearer(r)
    trader = bearer(login("trader@nexustrade.com", "Trader@123"))

    r = login("admin@nexustrade.com", "WrongPass1")
    check("wrong password -> 401 'Invalid email or password'", r.status_code == 401 and r.json()["detail"] == "Invalid email or password")
    r2 = login("nobody@nexustrade.com", "Whatever1")
    check("unknown email gives the SAME 401 message (no user enumeration)", r2.status_code == 401 and r2.json()["detail"] == r.json()["detail"])
    check("empty email -> 422", login("", "Admin@123").status_code == 422)
    check("malformed email -> 422", login("not-an-email", "Admin@123").status_code == 422)
    check("empty password -> 422", login("admin@nexustrade.com", "").status_code == 422)
    check("system market-maker account cannot log in", login("market-maker@nexustrade.system", "x").status_code in (401, 422))

    check("no token -> 401 on /orders", client.get("/api/v1/orders").status_code == 401)
    check("garbage token -> 401", client.get("/api/v1/orders", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401)
    check("/auth/me returns the logged-in user", client.get("/api/v1/auth/me", headers=admin).json()["email"] == "admin@nexustrade.com")

    print("── Role-based access ──────────────────────────────────────")
    check("trader is forbidden from the staff directory (403)", client.get("/api/v1/employees", headers=trader).status_code == 403)
    check("trader cannot add employees (403)", client.post("/api/v1/employees", headers=trader, json={}).status_code in (403, 422))
    check("admin can list employees", client.get("/api/v1/employees", headers=admin).status_code == 200)
    check("trader CAN trade (balance endpoint)", client.get("/api/v1/users/me/balance", headers=trader).status_code == 200)

    print("── Employees: add ─────────────────────────────────────────")
    base = len(client.get("/api/v1/employees", headers=admin).json())
    check("seeded directory has 14 employees", base == 14)
    new = {"name": "Selenium Tester", "email": "selenium.tester@nexustrade.com", "position": "Trader",
           "desk": "Equities", "status": "Active", "phone": "+91 98765 43210"}
    r = client.post("/api/v1/employees", headers=admin, json=new)
    check("add employee -> 201", r.status_code == 201)
    emp_id = r.json()["id"]
    check("count went up by one", len(client.get("/api/v1/employees", headers=admin).json()) == base + 1)
    check("duplicate email -> 409", client.post("/api/v1/employees", headers=admin, json=new).status_code == 409)
    bad = dict(new, email="x2@nexustrade.com")
    check("name with digits -> 422", client.post("/api/v1/employees", headers=admin, json=dict(bad, name="R2D2")).status_code == 422)
    check("bad email -> 422", client.post("/api/v1/employees", headers=admin, json=dict(bad, email="nope")).status_code == 422)
    check("unknown desk -> 422", client.post("/api/v1/employees", headers=admin, json=dict(bad, desk="Catering")).status_code == 422)

    print("── Employees: search by name ──────────────────────────────")
    names = lambda q: [e["name"] for e in client.get("/api/v1/employees", params={"search": q}, headers=admin).json()]
    check("search 'selenium' finds the new employee", names("selenium") == ["Selenium Tester"])
    check("search is case-insensitive", names("SELENIUM") == ["Selenium Tester"])
    check("partial match 'priya' -> Priya Nair", names("priya") == ["Priya Nair"])
    check("nonsense search -> empty list", names("zzzzqqq") == [])
    check("search does NOT match e-mail domain ('nexustrade')", names("nexustrade") == [])
    check("'%' is treated literally, not as wildcard", names("%") == [])

    print("── Employees: update ──────────────────────────────────────")
    r = client.patch(f"/api/v1/employees/{emp_id}", headers=admin, json={"position": "Senior Trader", "desk": "Derivatives"})
    check("patch -> 200 and new values returned", r.status_code == 200 and r.json()["position"] == "Senior Trader" and r.json()["desk"] == "Derivatives")
    got = client.get(f"/api/v1/employees/{emp_id}", headers=admin).json()
    check("change persisted", got["position"] == "Senior Trader" and got["name"] == "Selenium Tester")
    check("empty patch -> 400", client.patch(f"/api/v1/employees/{emp_id}", headers=admin, json={}).status_code == 400)
    check("patch to someone else's e-mail -> 409", client.patch(f"/api/v1/employees/{emp_id}", headers=admin, json={"email": "aarav.mehta@nexustrade.com"}).status_code == 409)
    check("patch unknown id -> 404", client.patch("/api/v1/employees/nope", headers=admin, json={"desk": "Risk"}).status_code == 404)

    print("── Employees: delete + stats ──────────────────────────────")
    st = client.get("/api/v1/employees/stats", headers=admin).json()
    check("stats add up (active + on_leave == total)", st["active"] + st["on_leave"] == st["total"] == base + 1)
    check("delete -> 200", client.delete(f"/api/v1/employees/{emp_id}", headers=admin).status_code == 200)
    check("deleted employee is gone (404)", client.get(f"/api/v1/employees/{emp_id}", headers=admin).status_code == 404)

    print("── Market simulator ───────────────────────────────────────")
    ok = True
    for _ in range(25):
        market_data.tick_all()
        for sym in market_data.STOCKS:
            snap = engine.depth_snapshot(sym)
            if snap["bids"] and snap["asks"] and snap["bids"][0]["price"] >= snap["asks"][0]["price"]:
                ok = False
    check("book is never crossed over 25 ticks x 5 symbols", ok)
    sizes = [len(engine.get_book(s).asks._levels) + len(engine.get_book(s).bids._levels) for s in market_data.STOCKS]
    check("book does not grow without bound (<= 40 price levels per symbol)", max(sizes) <= 40)
    check("overview endpoint returns all 5 symbols with sparklines",
          len(client.get("/api/v1/market/overview").json()) == 5 and all(len(r["spark"]) >= 10 for r in client.get("/api/v1/market/overview").json()))
    check("history endpoint returns candles", len(client.get("/api/v1/market/history/AAPL?limit=50").json()) == 50)
    check("tape endpoint works", client.get("/api/v1/market/tape/AAPL").status_code == 200)

    print("── Resting order completes when the market trades through it ──")
    sym = "AAPL"
    snap = engine.depth_snapshot(sym)
    bid_px = round(snap["asks"][0]["price"] - 0.05, 2)           # just under the best ask: rests
    r = client.post("/api/v1/orders", headers=trader, json={"symbol": sym, "side": "BUY", "type": "LIMIT", "price": bid_px, "quantity": 3})
    oid = r.json()["id"]
    check("limit buy just under the ask rests as OPEN", r.json()["status"] == "OPEN")
    market_data._mid[sym] = bid_px - 3.0                          # market gaps down through our bid
    for _ in range(3):
        market_data.tick_all()
    o = client.get(f"/api/v1/orders/{oid}", headers=trader).json()
    check(f"after the market moves through it the order is FILLED (was stuck on OPEN before): {o['status']} {o['filled_qty']}/{o['quantity']}",
          o["status"] == "FILLED" and o["filled_qty"] == 3)

    print()
    print("── Sign-up (register) ─────────────────────────────────────")
    import threading
    def register(name, email, password, **extra):
        return client.post("/api/v1/auth/register", json={"name": name, "email": email, "password": password, **extra})

    r = register("  Nina   Patel ", "Nina.Patel@Example.com", "Sup3rSecret")
    check("valid sign-up -> 201 + token", r.status_code == 201 and "access_token" in r.json())
    check("new account is a TRADER with a tidied name and lower-cased e-mail",
          r.json()["user"] == {"id": r.json()["user"]["id"], "email": "nina.patel@example.com", "name": "Nina Patel", "role": "trader"})
    nina = bearer(r)
    check("the returned token works at once (/auth/me)", client.get("/api/v1/auth/me", headers=nina).json()["email"] == "nina.patel@example.com")
    check("new trader starts with the standard cash", client.get("/api/v1/users/me/balance", headers=nina).json()["cash_balance"] == 1_000_000.0)
    check("can sign in afterwards with the chosen password", login("nina.patel@example.com", "Sup3rSecret").status_code == 200)
    check("a wrong password is still rejected for the new account", login("nina.patel@example.com", "Sup3rSecreT").status_code == 401)
    db = models.SessionLocal()
    row = db.query(models.User).filter_by(email="nina.patel@example.com").first()
    check("password is stored as a bcrypt hash, never in clear", row.password_hash.startswith("$2") and "Sup3rSecret" not in row.password_hash)
    db.close()

    r = register("Nina Again", "NINA.PATEL@example.com", "Sup3rSecret")
    check("duplicate e-mail (any letter case) -> 409", r.status_code == 409 and "already exists" in r.json()["detail"])
    check("cannot register over a seeded demo account -> 409", register("Evil Twin", "admin@nexustrade.com", "Sup3rSecret").status_code == 409)

    r = register("Mallory Admin", "mallory@example.com", "Sup3rSecret", role="admin", is_admin=True, cash_balance=9e12)
    check("a client-supplied role / balance is ignored: still a trader", r.status_code == 201 and r.json()["user"]["role"] == "trader")
    mallory = bearer(r)
    check("...so the staff directory stays forbidden (403)", client.get("/api/v1/employees", headers=mallory).status_code == 403)
    check("...and the balance is the standard cash, not the one asked for", client.get("/api/v1/users/me/balance", headers=mallory).json()["cash_balance"] == 1_000_000.0)

    BAD = [
        ("empty name", ("", "a@example.com", "Sup3rSecret"), "Name is required"),
        ("one-letter name", ("J", "a@example.com", "Sup3rSecret"), "letters"),
        ("digits in name", ("R2D2", "a@example.com", "Sup3rSecret"), "letters"),
        ("empty e-mail", ("Jo Ng", "", "Sup3rSecret"), "Email is required"),
        ("malformed e-mail", ("Jo Ng", "not-an-email", "Sup3rSecret"), "valid email"),
        ("empty password", ("Jo Ng", "a@example.com", ""), "Password is required"),
        ("7-character password", ("Jo Ng", "a@example.com", "Abcde1f"), "at least 8"),
        ("letters-only password", ("Jo Ng", "a@example.com", "abcdefghij"), "letter and a number"),
        ("digits-only password", ("Jo Ng", "a@example.com", "1234567890"), "letter and a number"),
        ("password equal to e-mail", ("Jo Ng", "jo1@example.com", "jo1@example.com"), "must not be your email"),
    ]
    for label, args, expect in BAD:
        r = register(*args)
        check(f"rejected with 422 - {label}", r.status_code == 422 and expect in r.json()["detail"])
    check("missing field -> 422", client.post("/api/v1/auth/register", json={"email": "a@example.com"}).status_code == 422)
    db = models.SessionLocal()
    check("none of the rejected requests created an account", db.query(models.User).filter(models.User.email.in_(["a@example.com", "jo1@example.com"])).count() == 0)
    db.close()

    results = []
    def race():
        results.append(register("Race Runner", "race@example.com", "Sup3rSecret").status_code)
    threads = [threading.Thread(target=race) for _ in range(8)]
    [t.start() for t in threads]; [t.join() for t in threads]
    check(f"8 simultaneous sign-ups for one e-mail -> exactly one account ({results.count(201)}x 201, {results.count(409)}x 409)",
          results.count(201) == 1 and results.count(409) == 7)

    sym = "AAPL"
    r = client.post("/api/v1/orders", headers=nina, json={"symbol": sym, "side": "BUY", "type": "MARKET", "quantity": 5})
    check("a freshly registered trader can trade straight away (market buy fills)", r.status_code in (200, 201) and r.json()["status"] == "FILLED")

print()
print("=" * 70)
print("ALL V2 CHECKS PASSED" if failures == 0 else f"{failures} CHECK(S) FAILED")
print("=" * 70)
sys.exit(1 if failures else 0)
