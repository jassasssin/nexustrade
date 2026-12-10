#!/usr/bin/env python3
"""Re-runs the four scenarios that exposed defects in the ORIGINAL v1 code against the CURRENT code (v2), so 'before'
and 'after' are directly comparable.   usage:  python3 retest_v1_defects_on_v2.py   (starts its own backend)"""
import json, os, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
tmp = tempfile.mkdtemp(prefix="nexus-retest-")
sock = socket.socket(); sock.bind(("127.0.0.1", 0)); PORT = sock.getsockname()[1]; sock.close()
ENV = dict(os.environ, DATABASE_URL=f"sqlite:///{tmp}/retest.db", NEXUS_BCRYPT_ROUNDS="4", NEXUS_JWT_SECRET="retest-secret-0123456789abcdef")
B = f"http://127.0.0.1:{PORT}"


def call(method, path, body=None, headers=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def register(name, email):
    s, o = call("POST", "/api/v1/auth/register", {"name": name, "email": email, "password": "Retest12345"})
    assert s == 201, (s, o)
    return {"Authorization": "Bearer " + o["access_token"]}


results = {}
server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"],
                          cwd=ROOT, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            urllib.request.urlopen(B + "/health", timeout=1); break
        except Exception:
            time.sleep(0.3)
    print(f"# retest of the v1 defects on the CURRENT code - {time.strftime('%d %b %Y %H:%M')}\n")

    # ── DEF-002 authentication ───────────────────────────────────────────────
    print("=== DEF-002  authentication (v1: identity came from ?x_user_email=, no password) ===")
    alice = register("Alice Retest", "alice.retest@example.com")
    s1, _ = call("POST", "/api/v1/orders?x_user_email=alice.retest@example.com", {"symbol": "AAPL", "side": "BUY", "type": "LIMIT", "price": 100.0, "quantity": 5})
    s2, _ = call("GET", "/api/v1/orders?x_user_email=alice.retest@example.com")
    s3, _ = call("GET", "/api/v1/orders", headers={"X-User-Email": "alice.retest@example.com"})
    s4, _ = call("GET", "/api/v1/users/me/balance?x_user_email=mallory@example.com")
    s5, _ = call("POST", "/api/v1/auth/login", {"email": "mallory@example.com", "password": "Whatever123"})
    s6, own = call("GET", "/api/v1/orders", headers=alice)
    print(f"order with ?x_user_email=alice and no token      -> HTTP {s1}   (v1: 201 Created)")
    print(f"read orders with ?x_user_email=alice, no token   -> HTTP {s2}   (v1: 200 + alice's orders)")
    print(f"read orders with X-User-Email header, no token   -> HTTP {s3}   (v1: 200)")
    print(f"balance of an invented e-mail                    -> HTTP {s4}   (v1: 200, account auto-created with Rs 10,00,000)")
    print(f"login as the invented e-mail                     -> HTTP {s5}   (no account exists)")
    print(f"alice's own token                                -> HTTP {s6}")
    results["DEF-002"] = (s1, s2, s3, s4, s5) == (401, 401, 401, 401, 401) and s6 == 200

    # ── DEF-003 crossed book over time ───────────────────────────────────────
    print("\n=== DEF-003  order book must never be crossed (v1: crossed within 10 s) ===")
    crossed = False
    for t in (0, 10, 20, 30):
        if t:
            time.sleep(10)
        _, b = call("GET", "/api/v1/market/orderbook/AAPL")
        bb, ba = b["bids"][0]["price"], b["asks"][0]["price"]
        crossed |= bb >= ba
        print(f"t={t:>2}s  bid levels={len(b['bids']):>3} ask levels={len(b['asks']):>3}  best bid={bb} best ask={ba}  CROSSED={bb >= ba}")
    results["DEF-003"] = not crossed

    # ── DEF-005 filled resting order must read FILLED ────────────────────────
    print("\n=== DEF-005  a fully filled resting order must read FILLED (v1: stayed OPEN, 5/5) ===")
    bob = register("Bob Retest", "bob.retest@example.com")
    ok = False
    for sym in ("AAPL", "TSLA", "GOOGL", "MSFT", "NVDA"):
        _, b = call("GET", f"/api/v1/market/orderbook/{sym}")
        bb, ba = b["bids"][0]["price"], b["asks"][0]["price"]
        px = round(ba - 0.02, 2)
        s, o = call("POST", "/api/v1/orders", {"symbol": sym, "side": "BUY", "type": "LIMIT", "price": px, "quantity": 5}, alice)
        if s != 201:
            print(f"{sym}: could not rest the order ({s} {o})"); continue
        print(f"{sym}: best bid {bb} / ask {ba}. Alice rests a limit BUY 5 @ {px}: status={o['status']}")
        call("POST", "/api/v1/orders", {"symbol": sym, "side": "BUY", "type": "MARKET", "quantity": 5}, bob)
        s, o2 = call("POST", "/api/v1/orders", {"symbol": sym, "side": "SELL", "type": "MARKET", "quantity": 5}, bob)
        s, mine = call("GET", f"/api/v1/orders/{o['id']}", headers=alice)
        print(f"       Bob market-sells 5: status={o2['status']} filled={o2['filled_qty']}")
        print(f"       Alice's order afterwards: status={mine['status']} filled_qty={mine['filled_qty']}/{mine['quantity']}")
        if mine["filled_qty"] == mine["quantity"]:        # Bob's sell really hit Alice's order
            ok = mine["status"] == "FILLED"
            break
    results["DEF-005"] = ok
finally:
    server.terminate()
    try:
        server.wait(10)
    except Exception:
        server.kill()

# ── DEF-004 book growth (in-process, same measurement as the v1 probe) ───────
print("\n=== DEF-004  the order book must not grow without bound (v1: 21,616 resting orders after 1 h) ===")
code = f'''
import os, sys
os.environ["DATABASE_URL"] = "sqlite:///{tmp}/growth.db"; os.environ["NEXUS_BCRYPT_ROUNDS"] = "4"
sys.path.insert(0, r"{ROOT}")
from app import models
models.init_db()
from app.matching_engine import engine
from app.market_data import STOCKS, seed_book, tick_all
for sym, base in STOCKS.items(): seed_book(sym, base)
def size(sym="AAPL"):
    b = engine.get_book(sym)
    return {{"resting_orders": sum(len(l) for l in b.bids._levels.values()) + sum(len(l) for l in b.asks._levels.values()),
            "price_levels": len(b.bids._levels) + len(b.asks._levels)}}
print("tick_all() runs once per second in production. AAPL book:")
print("  at start        ", size())
ticks = 0
for minutes in (1, 10, 60):
    while ticks < minutes * 60:
        tick_all(); ticks += 1
    print(f"  after {{minutes:>2}} min      ", size())
last = size()
print("RESULT", last["resting_orders"])
'''
out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, env=ENV).stdout
print("\n".join(l for l in out.splitlines() if not l.startswith("RESULT") and "WARNING" not in l and not l.startswith("INFO")))
final = [int(l.split()[1]) for l in out.splitlines() if l.startswith("RESULT")]
results["DEF-004"] = bool(final) and final[0] < 100

print("\n=== SUMMARY ===")
for k in sorted(results):
    print(f"{k}: {'FIXED - verified' if results[k] else 'STILL FAILING'}")
sys.exit(0 if all(results.values()) else 1)
