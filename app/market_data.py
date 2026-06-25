"""
Market data feed: seeds each symbol's book with synthetic liquidity and
broadcasts live price + depth updates over WebSocket, matching the
documented `ws://host/stream/{symbol}` endpoint.
"""
from __future__ import annotations

import asyncio
import json
import random
from typing import Dict, Set

from fastapi import WebSocket

from .matching_engine import engine, RestingOrder, next_seq
from . import models, execution

STOCKS = {
    "AAPL": 185.50,
    "TSLA": 248.20,
    "GOOGL": 175.80,
    "MSFT": 420.10,
    "NVDA": 875.30,
}

_market_maker_id: str | None = None


def get_market_maker_id() -> str:
    """
    Lazily creates (once) a real User row to back all synthetic seed liquidity.
    Every fill against seeded depth needs a real buyer_id/seller_id that exists
    in the users table - using a bare string with no row breaks the cash leg of
    settlement (see execution._settle_fill), so this is not optional plumbing.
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


def seed_book(symbol: str, base_price: float, levels: int = 8):
    """Populate a symbol's book with resting synthetic orders so real user
    orders have something to match against, mirroring a live exchange's depth."""
    mm_id = get_market_maker_id()
    book = engine.get_book(symbol)
    for i in range(levels):
        bid_price = round(base_price - (i + 1) * 0.15 - random.uniform(0, 0.05), 2)
        ask_price = round(base_price + (i + 1) * 0.15 + random.uniform(0, 0.05), 2)
        qty_b = random.randint(100, 1000)
        qty_s = random.randint(100, 1000)
        book.bids.add(RestingOrder(
            order_id=f"seed-{symbol}-b{i}-{next_seq()}", user_id=mm_id, symbol=symbol,
            side="BUY", price=bid_price, quantity=qty_b, seq=next_seq(),
        ))
        book.asks.add(RestingOrder(
            order_id=f"seed-{symbol}-a{i}-{next_seq()}", user_id=mm_id, symbol=symbol,
            side="SELL", price=ask_price, quantity=qty_s, seq=next_seq(),
        ))
    book.last_traded_price = base_price


def reseed_all():
    for sym, base in STOCKS.items():
        snap = engine.depth_snapshot(sym)
        ref = snap["last_traded_price"] or base
        drift = random.uniform(-0.4, 0.4)
        new_ref = max(base * 0.8, min(base * 1.2, ref + drift))
        seed_book(sym, new_ref, levels=3)  # top up depth without full reset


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
        for ws in self.subscribers.get(symbol, set()):
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(symbol, ws)


manager = ConnectionManager()


async def market_data_loop():
    """Background task: ticks prices and pushes book/price deltas to subscribers."""
    while True:
        await asyncio.sleep(1.0)
        reseed_all()
        for symbol in STOCKS:
            snap = engine.depth_snapshot(symbol)
            await manager.broadcast(symbol, {"type": "BOOK_UPDATE", **snap})
