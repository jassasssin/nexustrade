"""
Direct test of the matching engine's price-time priority — no HTTP layer involved.
Proves the exact requirement from the assignment brief: "match buyers and sellers
based on price and time priority."
"""
import sys
sys.path.insert(0, ".")

from app.matching_engine import MatchingEngine, RestingOrder, next_seq


def line(title):
    print(f"\n{'─'*70}\n{title}\n{'─'*70}")


# ── TEST 1: PRICE PRIORITY ───────────────────────────────────────────────
line("TEST 1 — Price priority: best price matched first")
eng = MatchingEngine()
book = eng.get_book("TEST")

# Three sell orders at different prices, worst first to prove sorting works
book.asks.add(RestingOrder("sell-A", "userA", "TEST", "SELL", 102.00, 100, next_seq()))
book.asks.add(RestingOrder("sell-B", "userB", "TEST", "SELL", 100.00, 100, next_seq()))  # best price
book.asks.add(RestingOrder("sell-C", "userC", "TEST", "SELL", 101.00, 100, next_seq()))

result = eng.match("buy-1", "buyer1", "TEST", "BUY", "LIMIT", price=103.00, quantity=100)
assert result.fills[0].sell_order_id == "sell-B", "Expected best-priced order (100.00) to match first"
print(f"PASS: matched against sell-B @ {result.fills[0].price} (lowest ask), not sell-A or sell-C")
print(f"      fills={[(f.sell_order_id, f.price) for f in result.fills]}")


# ── TEST 2: TIME PRIORITY (the gap from the audit) ───────────────────────
line("TEST 2 — Time priority: FIFO at the same price level")
eng2 = MatchingEngine()
book2 = eng2.get_book("TEST")

# Three sell orders at the IDENTICAL price, submitted in this order
book2.asks.add(RestingOrder("sell-first", "userA", "TEST", "SELL", 100.00, 50, next_seq()))
book2.asks.add(RestingOrder("sell-second", "userB", "TEST", "SELL", 100.00, 50, next_seq()))
book2.asks.add(RestingOrder("sell-third", "userC", "TEST", "SELL", 100.00, 50, next_seq()))

# A buy order that can only fill part of the depth -> must hit earliest order first
result2 = eng2.match("buy-2", "buyer1", "TEST", "BUY", "LIMIT", price=100.00, quantity=50)
assert result2.fills[0].sell_order_id == "sell-first", "Time priority violated: earliest order should match first"
print(f"PASS: matched against sell-first (earliest), not sell-second or sell-third")

# Fill the next 50 -> should hit sell-second, NOT sell-third
result3 = eng2.match("buy-3", "buyer2", "TEST", "BUY", "LIMIT", price=100.00, quantity=50)
assert result3.fills[0].sell_order_id == "sell-second", "Time priority violated on second match"
print(f"PASS: matched against sell-second (next in FIFO queue)")

result4 = eng2.match("buy-4", "buyer3", "TEST", "BUY", "LIMIT", price=100.00, quantity=50)
assert result4.fills[0].sell_order_id == "sell-third"
print(f"PASS: matched against sell-third (last remaining) — full FIFO order preserved")


# ── TEST 3: PARTIAL FILLS stay at front of queue (still earliest) ────────
line("TEST 3 — Partial fill: remaining qty keeps its time priority")
eng3 = MatchingEngine()
book3 = eng3.get_book("TEST")
book3.asks.add(RestingOrder("sell-big", "userA", "TEST", "SELL", 100.00, 100, next_seq()))
book3.asks.add(RestingOrder("sell-next", "userB", "TEST", "SELL", 100.00, 100, next_seq()))

r = eng3.match("buy-5", "buyer1", "TEST", "BUY", "LIMIT", price=100.00, quantity=40)
assert r.fills[0].sell_order_id == "sell-big" and r.fills[0].quantity == 40
remaining = book3.asks.peek_front(100.00)
assert remaining.order_id == "sell-big" and remaining.quantity == 60, "Partial fill should leave 60 resting at front"
print(f"PASS: sell-big partially filled (40/100), 60 remains resting FIRST in queue (not pushed back)")


# ── TEST 4: Price improvement — taker gets the resting (better) price ────
line("TEST 4 — Price improvement: execution at resting order's price, not taker's limit")
eng4 = MatchingEngine()
book4 = eng4.get_book("TEST")
book4.asks.add(RestingOrder("sell-cheap", "userA", "TEST", "SELL", 99.50, 100, next_seq()))

# Buyer is willing to pay up to 103, but should only pay 99.50 (the resting ask)
r4 = eng4.match("buy-6", "buyer1", "TEST", "BUY", "LIMIT", price=103.00, quantity=100)
assert r4.fills[0].price == 99.50, f"Expected execution at 99.50, got {r4.fills[0].price}"
print(f"PASS: buyer limit was 103.00, executed at {r4.fills[0].price} (seller's better price)")


# ── TEST 5: No cross -> order rests instead of matching ──────────────────
line("TEST 5 — No match when limit price doesn't cross the book")
eng5 = MatchingEngine()
book5 = eng5.get_book("TEST")
book5.asks.add(RestingOrder("sell-x", "userA", "TEST", "SELL", 105.00, 100, next_seq()))

r5 = eng5.match("buy-7", "buyer1", "TEST", "BUY", "LIMIT", price=100.00, quantity=50)
assert len(r5.fills) == 0 and r5.remaining_qty == 50
resting = book5.bids.peek_front(100.00)
assert resting is not None and resting.order_id == "buy-7"
print(f"PASS: buy limit 100.00 did not cross ask 105.00 -> order rests in book instead of matching")


# ── TEST 6: Market order sweeps multiple price levels ─────────────────────
line("TEST 6 — Market order sweeps book until filled")
eng6 = MatchingEngine()
book6 = eng6.get_book("TEST")
book6.asks.add(RestingOrder("a1", "u1", "TEST", "SELL", 100.00, 30, next_seq()))
book6.asks.add(RestingOrder("a2", "u2", "TEST", "SELL", 100.50, 30, next_seq()))
book6.asks.add(RestingOrder("a3", "u3", "TEST", "SELL", 101.00, 30, next_seq()))

r6 = eng6.match("buy-8", "buyer1", "TEST", "BUY", "MARKET", price=None, quantity=70)
prices_hit = [f.price for f in r6.fills]
assert prices_hit == [100.00, 100.50, 101.00], f"Expected sweep in price order, got {prices_hit}"
assert r6.remaining_qty == 0
print(f"PASS: market order swept 3 price levels in order: {prices_hit}, fully filled 70 shares")

line("ALL TESTS PASSED — price-time priority verified correct")
