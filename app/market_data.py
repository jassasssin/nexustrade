"""
Market data feed + simulated market maker.

Every second, for every symbol, the simulator:

  1. moves the mid price with a mean-reverting random walk,
  2. atomically replaces the market maker's resting quotes around that mid
     (engine.requote -> orders go through the matching engine, so the book can
     never be crossed and a quote that hits a customer's resting limit order
     really trades with it),
  3. settles those fills (cash + shares + order status) like any other trade,
  4. records a candle tick and a few simulated market prints for the tape,
  5. broadcasts the fresh book to WebSocket subscribers.

The liquidity is synthetic by design (see README: "what's real here"), but the
engine, settlement and API around it are the real thing.
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from typing import Dict, Set

from fastapi import WebSocket

from . import models, execution, feed
from .matching_engine import engine

logger = logging.getLogger("nexustrade.market")

STOCKS = {
    "AAPL": 185.50,
    "TSLA": 248.20,
    "GOOGL": 175.80,
    "MSFT": 420.10,
    "NVDA": 875.30,
}

LEVELS = 8
_market_maker_id: str | None = None
_mid: Dict[str, float] = {}


def get_market_maker_id() -> str:
    """
    Lazily creates (once) a real User row to back all synthetic liquidity.
    Every fill against the market maker needs a real buyer_id/seller_id that exists
    in the users table - the cash leg of settlement depends on it.
    """
    global _market_maker_id
    if _market_maker_id is None:
        db = models.SessionLocal()
        try:
            mm = execution.get_or_create_user(db, "market-maker@nexustrade.system", starting_balance=10**9)
            _market_maker_id = mm.id
        finally:
            db.close()
    return _market_maker_id


_size_state: Dict[str, Dict[str, list]] = {}


def _sizes(symbol: str):
    """Persistent per-level sizes: a slow random walk, deeper levels thicker (book-shaped)."""
    st = _size_state.setdefault(symbol, {
        "bid": [220 + i * 70 + random.uniform(-40, 40) for i in range(LEVELS)],
        "ask": [220 + i * 70 + random.uniform(-40, 40) for i in range(LEVELS)],
    })
    for side in ("bid", "ask"):
        for i in range(LEVELS):
            lo, hi = 90 + i * 25, 520 + i * 85
            st[side][i] = min(hi, max(lo, st[side][i] + random.gauss(0, 38)))
    return [int(x) for x in st["bid"]], [int(x) for x in st["ask"]]


def _quotes(mid: float, symbol: str = ""):
    """Two-sided ladder around `mid`: tight spread, widening steps, evolving size."""
    half_spread = max(0.02, round(mid * 0.0002, 2))
    step = max(0.02, round(mid * 0.00028, 2))
    bid_sz, ask_sz = _sizes(symbol or "_")
    asks, bids = [], []
    for i in range(LEVELS):
        asks.append((round(mid + half_spread + i * step, 2), ask_sz[i]))
        bids.append((round(mid - half_spread - i * step, 2), bid_sz[i]))
    return asks, bids


def seed_book(symbol: str, base_price: float, levels: int = LEVELS):
    """Initial quotes for a symbol (kept for backwards compatibility with the tests/README)."""
    mm_id = get_market_maker_id()
    _mid[symbol] = base_price
    asks, bids = _quotes(base_price, symbol)
    engine.requote(symbol, mm_id, asks[:levels], bids[:levels])
    engine.get_book(symbol).last_traded_price = base_price
    feed.backfill(symbol, base_price)


def _step_mid(symbol: str) -> float:
    base = STOCKS[symbol]
    mid = _mid.get(symbol, base)
    shock = random.gauss(0, base * 0.00045)
    pull = (base - mid) * 0.01            # gentle mean reversion keeps prices in a sane band
    mid = max(base * 0.8, min(base * 1.2, mid + shock + pull))
    _mid[symbol] = mid
    return mid


def _settle_fills(fills):
    if not fills:
        return
    db = models.SessionLocal()
    try:
        for f in fills:
            execution._settle_fill(db, f)
    finally:
        db.close()


def tick_all() -> Dict[str, dict]:
    """One simulator step for every symbol. Synchronous; the async loop runs it in a thread."""
    mm_id = get_market_maker_id()
    snaps: Dict[str, dict] = {}
    for symbol in STOCKS:
        mid = _step_mid(symbol)
        asks, bids = _quotes(mid, symbol)
        fills = engine.requote(symbol, mm_id, asks, bids)
        _settle_fills([f for f in fills if f.buyer_id != f.seller_id])

        book = engine.get_book(symbol)
        if book.fresh_trade:
            book.fresh_trade = False          # a real customer fill just set last_traded_price
        else:
            book.last_traded_price = round(mid, 2)

        # simulated market flow (display only: prints on the tape + candle volume)
        half = max(0.01, round(mid * 0.0002, 2))
        for _ in range(random.choice((0, 1, 1, 2, 3))):
            side = random.choice(("BUY", "SELL"))
            px = round(mid + (half if side == "BUY" else -half), 2)
            feed.record_print(symbol, px, random.randint(5, 150), side, "market")

        feed.record_tick(symbol, book.last_traded_price)
        snap = engine.depth_snapshot(symbol)
        snap["mid"] = round(mid, 2)
        snap["ts"] = time.time()
        feed.record_book(symbol, snap)
        snaps[symbol] = snap
    return snaps


class ConnectionManager:
    def __init__(self):
        self.subscribers: Dict[str, Set[WebSocket]] = {}

    async def connect(self, symbol: str, ws: WebSocket):
        await ws.accept()
        self.subscribers.setdefault(symbol, set()).add(ws)

    def disconnect(self, symbol: str, ws: WebSocket):
        self.subscribers.get(symbol, set()).discard(ws)

    async def broadcast(self, symbol: str, message: dict):
        dead = []
        for ws in list(self.subscribers.get(symbol, set())):
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(symbol, ws)


manager = ConnectionManager()


async def market_data_loop():
    """Background task: tick the market, then push book updates to subscribers."""
    while True:
        await asyncio.sleep(1.0)
        try:
            snaps = await asyncio.to_thread(tick_all)
        except Exception:  # never let one bad tick kill the feed
            logger.exception("market tick failed")
            continue
        for symbol, snap in snaps.items():
            await manager.broadcast(symbol, {"type": "BOOK_UPDATE", **snap})
