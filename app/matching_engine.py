"""
Matching engine implementing strict price-time priority.

Design:
- One order book per symbol, held in memory (this is the "Redis sorted set" of the
  architecture doc, simulated in-process for the demo).
- Buy side is a max-heap on price (highest bid matched first).
- Sell side is a min-heap on price (lowest ask matched first).
- Within the same price, a FIFO deque preserves arrival order -> TIME priority.
- Heap entries are (price_key, insertion_seq, order_id). insertion_seq is a strictly
  increasing global counter, so ties on price always resolve to the earliest order,
  which is the textbook price-time priority rule.

This module is intentionally synchronous and single-threaded per process: each symbol's
book is only ever mutated by the matching loop for that symbol, which is how a real
matching engine avoids locks on the hot path (see architecture doc -> per-symbol
partitioning). Concurrency across symbols is achieved by running independent instances,
not by sharing this data structure across threads.
"""
from __future__ import annotations

import heapq
import itertools
import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Deque, Dict, List, Optional, Tuple

_seq_counter = itertools.count()
_seq_lock = threading.Lock()


def next_seq() -> int:
    with _seq_lock:
        return next(_seq_counter)


@dataclass
class RestingOrder:
    order_id: str
    user_id: str
    symbol: str
    side: str  # "BUY" | "SELL"
    price: float
    quantity: int  # remaining quantity
    seq: int
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Fill:
    buy_order_id: str
    sell_order_id: str
    buyer_id: str
    seller_id: str
    symbol: str
    price: float
    quantity: int


@dataclass
class MatchResult:
    fills: List[Fill] = field(default_factory=list)
    remaining_qty: int = 0
    rejected_reason: Optional[str] = None

    @property
    def fully_filled(self) -> bool:
        return self.remaining_qty == 0 and not self.rejected_reason

    @property
    def matched_qty(self) -> int:
        return sum(f.quantity for f in self.fills)


class PriceLevel:
    """FIFO queue of resting orders at a single price -> enforces TIME priority."""

    __slots__ = ("price", "queue")

    def __init__(self, price: float):
        self.price = price
        self.queue: Deque[RestingOrder] = deque()

    def __len__(self):
        return len(self.queue)


class OrderBookSide:
    """
    One side (bids or asks) of a symbol's order book.
    Uses a heap keyed by price for O(log n) best-price lookup, and a dict of
    PriceLevel FIFO queues for O(1) time-priority pop at a given price.
    """

    def __init__(self, side: str):
        self.side = side  # "BUY" or "SELL"
        self._heap: List[Tuple[float, float]] = []  # (heap_key, price) for dedupe ordering
        self._levels: Dict[float, PriceLevel] = {}

    def _heap_key(self, price: float) -> float:
        # Max-heap for BUY (best = highest price) -> negate price so heapq (min-heap) works
        return -price if self.side == "BUY" else price

    def best_price(self) -> Optional[float]:
        while self._heap:
            _, price = self._heap[0]
            level = self._levels.get(price)
            if level and len(level):
                return price
            heapq.heappop(self._heap)  # stale/empty level, discard
        return None

    def add(self, order: RestingOrder):
        level = self._levels.get(order.price)
        if level is None:
            level = PriceLevel(order.price)
            self._levels[order.price] = level
            heapq.heappush(self._heap, (self._heap_key(order.price), order.price))
        level.queue.append(order)

    def peek_front(self, price: float) -> Optional[RestingOrder]:
        level = self._levels.get(price)
        if level and len(level):
            return level.queue[0]
        return None

    def pop_front(self, price: float) -> Optional[RestingOrder]:
        level = self._levels.get(price)
        if level and len(level):
            order = level.queue.popleft()
            if not level.queue:
                del self._levels[price]  # heap entry goes stale and is discarded lazily by best_price()
            return order
        return None

    def remove_order(self, order_id: str) -> bool:
        """Cancel: scan all levels (cancellations are rare relative to matches)."""
        for price, level in self._levels.items():
            for i, o in enumerate(level.queue):
                if o.order_id == order_id:
                    del level.queue[i]
                    if not level.queue:
                        del self._levels[price]
                    return True
        return False

    def remove_user_orders(self, user_id: str) -> int:
        """Pull every resting order of one user (used to refresh market-maker quotes)."""
        removed = 0
        for price in list(self._levels):
            level = self._levels[price]
            kept = deque(o for o in level.queue if o.user_id != user_id)
            removed += len(level.queue) - len(kept)
            if kept:
                level.queue = kept
            else:
                del self._levels[price]
        if removed:
            # rebuild the heap so stale entries from deleted levels cannot pile up
            self._heap = [(self._heap_key(p), p) for p in self._levels]
            heapq.heapify(self._heap)
        return removed

    def depth(self, n: int = 8) -> List[Tuple[float, int, int]]:
        """Top-n price levels as (price, total_qty, order_count), best price first."""
        prices = sorted(self._levels.keys(), key=self._heap_key)
        out = []
        for p in prices:
            level = self._levels[p]
            if len(level) == 0:
                continue
            total_qty = sum(o.quantity for o in level.queue)
            out.append((p, total_qty, len(level)))
            if len(out) >= n:
                break
        return out


class SymbolBook:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.bids = OrderBookSide("BUY")
        self.asks = OrderBookSide("SELL")
        self.last_traded_price: Optional[float] = None
        self.fresh_trade = False  # True when a real match happened since the simulator last looked

    def best_bid(self) -> Optional[float]:
        return self.bids.best_price()

    def best_ask(self) -> Optional[float]:
        return self.asks.best_price()


class MatchingEngine:
    """
    Central matching engine holding one SymbolBook per traded symbol.
    match() is the single entry point: it attempts to fill an incoming order
    against the resting book, and inserts any unfilled remainder as a resting
    order (price-time priority maintained automatically by OrderBookSide).
    """

    def __init__(self):
        self._books: Dict[str, SymbolBook] = {}
        self._lock = threading.RLock()  # demo-level safety; real system shards by symbol (re-entrant so requote() is atomic)

    def _book(self, symbol: str) -> SymbolBook:
        if symbol not in self._books:
            self._books[symbol] = SymbolBook(symbol)
        return self._books[symbol]

    def get_book(self, symbol: str) -> SymbolBook:
        return self._book(symbol)

    def cancel(self, symbol: str, order_id: str, side: str) -> bool:
        with self._lock:
            book = self._book(symbol)
            target = book.bids if side == "BUY" else book.asks
            return target.remove_order(order_id)

    def match(
        self,
        order_id: str,
        user_id: str,
        symbol: str,
        side: str,
        order_type: str,
        price: Optional[float],
        quantity: int,
    ) -> MatchResult:
        """
        Attempt to match an incoming order against the resting book.
        Implements strict price-time priority:
          - price priority: best price always matched first (best_bid/best_ask)
          - time priority: within a price level, FIFO (earliest order_id matched first)
        Execution price = the RESTING order's price (price improvement for the taker).
        """
        with self._lock:
            book = self._book(symbol)
            result = MatchResult(remaining_qty=quantity)
            opposite = book.asks if side == "BUY" else book.bids

            while result.remaining_qty > 0:
                best_price = opposite.best_price()
                if best_price is None:
                    break  # no liquidity left

                if order_type == "LIMIT":
                    crosses = (price >= best_price) if side == "BUY" else (price <= best_price)
                    if not crosses:
                        break  # best opposing price is worse than our limit -> stop matching

                resting = opposite.peek_front(best_price)
                if resting is None:
                    break

                trade_qty = min(result.remaining_qty, resting.quantity)
                exec_price = resting.price  # passive side sets the price (price improvement)

                if side == "BUY":
                    fill = Fill(order_id, resting.order_id, user_id, resting.user_id, symbol, exec_price, trade_qty)
                else:
                    fill = Fill(resting.order_id, order_id, resting.user_id, user_id, symbol, exec_price, trade_qty)

                result.fills.append(fill)
                result.remaining_qty -= trade_qty
                resting.quantity -= trade_qty
                book.last_traded_price = exec_price
                book.fresh_trade = True

                if resting.quantity == 0:
                    opposite.pop_front(best_price)
                # else: resting order partially filled, stays at front of queue (still earliest)

            if result.remaining_qty > 0:
                if order_type == "MARKET":
                    # Unfilled market order remainder is rejected, not resting (no price to rest at)
                    if result.matched_qty == 0:
                        result.rejected_reason = "No resting liquidity available for market order"
                else:
                    same_side = book.bids if side == "BUY" else book.asks
                    same_side.add(RestingOrder(
                        order_id=order_id, user_id=user_id, symbol=symbol, side=side,
                        price=price, quantity=result.remaining_qty, seq=next_seq(),
                    ))

            return result

    def requote(self, symbol: str, maker_id: str, asks, bids) -> List[Fill]:
        """
        Atomically replace a market maker's resting quotes.

        Old quotes are removed and the new ones are submitted THROUGH match(), so a quote
        that would cross a customer's resting order trades with it instead of sitting on
        top of it (that is what produced a crossed book before). Returns the fills against
        customer orders; the caller settles them.

        asks / bids: iterables of (price, quantity).
        """
        fills: List[Fill] = []
        with self._lock:
            book = self._book(symbol)
            book.bids.remove_user_orders(maker_id)
            book.asks.remove_user_orders(maker_id)
            for side, levels in (("SELL", asks), ("BUY", bids)):
                for price, qty in levels:
                    res = self.match(
                        order_id=f"mm-{symbol}-{next_seq()}", user_id=maker_id, symbol=symbol,
                        side=side, order_type="LIMIT", price=price, quantity=qty,
                    )
                    fills.extend(res.fills)
        return fills

    def depth_snapshot(self, symbol: str, levels: int = 8) -> dict:
        book = self._book(symbol)
        return {
            "symbol": symbol,
            "bids": [{"price": p, "qty": q, "orders": n} for p, q, n in book.bids.depth(levels)],
            "asks": [{"price": p, "qty": q, "orders": n} for p, q, n in book.asks.depth(levels)],
            "last_traded_price": book.last_traded_price,
        }


# Module-level singleton — one engine instance per process, shared across requests.
engine = MatchingEngine()
