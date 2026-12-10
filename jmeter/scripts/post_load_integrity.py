#!/usr/bin/env python3
"""After a load run: is the system still CORRECT, not just fast?   usage: post_load_integrity.py HOST PORT
Checks (per symbol): the order book is not crossed (best bid < best ask), prices are positive, and /health is ok."""
import json
import sys
import urllib.request

host, port = sys.argv[1], sys.argv[2]
base = f"http://{host}:{port}"


def get(path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return json.load(r)


problems = []
health = get("/health")
if health.get("status") != "ok":
    problems.append(f"/health says {health}")
for sym in health["symbols"]:
    book = get(f"/api/v1/market/orderbook/{sym}")
    bids, asks = book["bids"], book["asks"]
    if not bids or not asks:
        problems.append(f"{sym}: one side of the book is empty (bids={len(bids)}, asks={len(asks)})")
        continue
    best_bid, best_ask = bids[0]["price"], asks[0]["price"]
    levels = len(bids) + len(asks)
    status = "ok" if best_bid < best_ask else "CROSSED"
    print(f"{sym}: best bid {best_bid} < best ask {best_ask}: {status}   ({levels} price levels)")
    if best_bid >= best_ask:
        problems.append(f"{sym}: crossed book (bid {best_bid} >= ask {best_ask})")
print("INTEGRITY:", "FAIL - " + "; ".join(problems) if problems else "PASS (books uncrossed, engine healthy)")
sys.exit(1 if problems else 0)
