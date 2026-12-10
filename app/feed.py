"""
Market feed state shared by the simulator (writer) and the REST API (reader):

  * per-symbol OHLCV candles (5-second buckets) for the price chart
  * a rolling tape of recent prints (simulated flow + real fills)
  * static company metadata for the watchlist

All access goes through one lock because the simulator runs in a worker thread
while HTTP handlers read concurrently.
"""
from __future__ import annotations

import random
import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional

CANDLE_SECONDS = 5
MAX_CANDLES = 360
MAX_TAPE = 60

STOCK_META: Dict[str, Dict[str, str]] = {
    "AAPL": {"name": "Apple Inc.", "sector": "Hardware"},
    "TSLA": {"name": "Tesla, Inc.", "sector": "Automotive"},
    "GOOGL": {"name": "Alphabet Inc.", "sector": "Internet"},
    "MSFT": {"name": "Microsoft Corp.", "sector": "Software"},
    "NVDA": {"name": "NVIDIA Corp.", "sector": "Semiconductors"},
}

_books: Dict[str, Deque[dict]] = {}
_lock = threading.RLock()
_candles: Dict[str, Deque[dict]] = {}
_tape: Dict[str, Deque[dict]] = {}


def _bucket(ts: float) -> int:
    return int(ts // CANDLE_SECONDS) * CANDLE_SECONDS


def reset():
    with _lock:
        _candles.clear()
        _tape.clear()
        _books.clear()


def backfill(symbol: str, price_now: float, bars: int = 120):
    """Give the chart a believable history on first start (random walk ending at `price_now`)."""
    rng = random.Random(symbol)  # deterministic per symbol -> stable look between restarts
    closes = [0.0]
    for _ in range(bars):
        closes.append(closes[-1] + rng.gauss(0, price_now * 0.00035))
    shift = price_now - closes[-1]
    closes = [c + shift for c in closes]
    now_b = _bucket(time.time())
    with _lock:
        dq = _candles.setdefault(symbol, deque(maxlen=MAX_CANDLES))
        dq.clear()
        for i in range(1, len(closes)):
            o, c = closes[i - 1], closes[i]
            wick = abs(rng.gauss(0, price_now * 0.00025))
            dq.append({
                "t": now_b - (len(closes) - 1 - i) * CANDLE_SECONDS,
                "o": round(o, 2), "c": round(c, 2),
                "h": round(max(o, c) + wick, 2), "l": round(min(o, c) - wick, 2),
                "v": rng.randint(300, 2500),
            })
        _tape.setdefault(symbol, deque(maxlen=MAX_TAPE))


def record_tick(symbol: str, price: float, volume: int = 0):
    now_b = _bucket(time.time())
    with _lock:
        dq = _candles.setdefault(symbol, deque(maxlen=MAX_CANDLES))
        if dq and dq[-1]["t"] == now_b:
            c = dq[-1]
            c["c"] = round(price, 2)
            c["h"] = max(c["h"], round(price, 2))
            c["l"] = min(c["l"], round(price, 2))
            c["v"] += volume
        else:
            prev = dq[-1]["c"] if dq else price
            dq.append({"t": now_b, "o": prev, "c": round(price, 2),
                       "h": round(max(prev, price), 2), "l": round(min(prev, price), 2), "v": volume})


def record_print(symbol: str, price: float, qty: int, side: str, source: str = "market"):
    with _lock:
        _tape.setdefault(symbol, deque(maxlen=MAX_TAPE)).appendleft({
            "t": time.time(), "price": round(price, 2), "qty": int(qty), "side": side, "source": source,
        })
        dq = _candles.get(symbol)
        if dq:
            dq[-1]["v"] += int(qty)


def candles(symbol: str, limit: int = 90) -> List[dict]:
    with _lock:
        return [dict(c) for c in list(_candles.get(symbol, []))[-limit:]]


def tape(symbol: str, limit: int = 30) -> List[dict]:
    with _lock:
        return [dict(t) for t in list(_tape.get(symbol, []))[:limit]]


def closes(symbol: str, n: int = 40) -> List[float]:
    with _lock:
        return [c["c"] for c in list(_candles.get(symbol, []))[-n:]]


def day_range(symbol: str) -> Optional[dict]:
    with _lock:
        dq = _candles.get(symbol)
        if not dq:
            return None
        return {"high": max(c["h"] for c in dq), "low": min(c["l"] for c in dq),
                "volume": sum(c["v"] for c in dq)}


def record_book(symbol: str, snap: dict):
    """Keep the last 60 order-book snapshots (one per tick) for the 3D liquidity view."""
    with _lock:
        _books.setdefault(symbol, deque(maxlen=60)).appendleft({
            "ts": snap.get("ts", time.time()), "bids": snap["bids"], "asks": snap["asks"],
        })


def book_history(symbol: str, limit: int = 34) -> List[dict]:
    with _lock:
        return list(_books.get(symbol, []))[:limit]
