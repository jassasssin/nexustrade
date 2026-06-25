"""
NexusTrade backend — implements every endpoint from the assignment's API design doc,
backed by a real price-time priority matching engine and ACID trade settlement.

Run:
    uvicorn app.main:app --reload --port 8000

Docs:
    http://localhost:8000/docs   (FastAPI auto-generated OpenAPI UI)
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import models, schemas, execution
from .market_data import manager, market_data_loop, seed_book, STOCKS
from .matching_engine import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("nexustrade.api")

_bg_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    models.init_db()
    for sym, base in STOCKS.items():
        seed_book(sym, base)
    import asyncio
    global _bg_task
    _bg_task = asyncio.create_task(market_data_loop())
    logger.info("NexusTrade backend started. Seeded books for: %s", list(STOCKS.keys()))
    yield
    if _bg_task:
        _bg_task.cancel()


app = FastAPI(title="NexusTrade API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = models.SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(db: Session = Depends(get_db), x_user_email: str = "demo@nexustrade.dev") -> models.User:
    """
    Simplified auth for the assignment demo: identifies the user by an
    `X-User-Email` header instead of full JWT auth (documented separately
    in the API design as POST /auth/login). Swap this for real JWT
    validation before this touches production.
    """
    return execution.get_or_create_user(db, x_user_email)


# ─── Health ────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "symbols": list(STOCKS.keys())}


# ─── Orders ────────────────────────────────────────────────────────────────
@app.post("/api/v1/orders", response_model=schemas.OrderOut, status_code=201)
def create_order(
    payload: schemas.OrderCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    if payload.type == "LIMIT" and payload.price is None:
        raise HTTPException(400, "price is required for LIMIT orders")
    if payload.symbol not in STOCKS:
        raise HTTPException(400, f"Unknown symbol {payload.symbol}")

    try:
        order = execution.place_order(
            db, user_id=user.id, symbol=payload.symbol, side=payload.side,
            order_type=payload.type, price=payload.price, quantity=payload.quantity,
            idempotency_key=payload.idempotency_key,
        )
    except execution.InsufficientFundsError as e:
        raise HTTPException(422, str(e))
    except execution.InsufficientHoldingsError as e:
        raise HTTPException(422, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))

    return schemas.OrderOut.from_model(order)


@app.get("/api/v1/orders/{order_id}", response_model=schemas.OrderOut)
def get_order(order_id: str, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    order = db.query(models.Order).filter_by(id=order_id, user_id=user.id).first()
    if not order:
        raise HTTPException(404, "Order not found")
    return schemas.OrderOut.from_model(order)


@app.get("/api/v1/orders", response_model=List[schemas.OrderOut])
def list_orders(
    symbol: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    q = db.query(models.Order).filter_by(user_id=user.id)
    if symbol:
        q = q.filter_by(symbol=symbol)
    if status:
        q = q.filter_by(status=models.OrderStatus(status))
    orders = q.order_by(models.Order.created_at.desc()).limit(200).all()
    return [schemas.OrderOut.from_model(o) for o in orders]


@app.delete("/api/v1/orders/{order_id}", response_model=schemas.OrderOut)
def cancel_order(order_id: str, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    try:
        order = execution.cancel_order(db, user.id, order_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return schemas.OrderOut.from_model(order)


# ─── Trades ────────────────────────────────────────────────────────────────
@app.get("/api/v1/trades", response_model=List[schemas.TradeOut])
def list_trades(
    symbol: Optional[str] = None,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    q = db.query(models.Trade).filter(
        (models.Trade.buyer_id == user.id) | (models.Trade.seller_id == user.id)
    )
    if symbol:
        q = q.filter_by(symbol=symbol)
    trades = q.order_by(models.Trade.executed_at.desc()).limit(200).all()
    out = []
    for t in trades:
        side = "BUY" if t.buyer_id == user.id else "SELL"
        out.append(schemas.TradeOut(
            id=t.id, symbol=t.symbol, price=t.price, quantity=t.quantity,
            side=side, executed_at=t.executed_at,
        ))
    return out


@app.get("/api/v1/trades/{trade_id}", response_model=schemas.TradeOut)
def get_trade(trade_id: str, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    t = db.query(models.Trade).filter_by(id=trade_id).first()
    if not t or (t.buyer_id != user.id and t.seller_id != user.id):
        raise HTTPException(404, "Trade not found")
    side = "BUY" if t.buyer_id == user.id else "SELL"
    return schemas.TradeOut(id=t.id, symbol=t.symbol, price=t.price, quantity=t.quantity, side=side, executed_at=t.executed_at)


# ─── Market data (REST snapshot) ──────────────────────────────────────────
@app.get("/api/v1/market/orderbook/{symbol}", response_model=schemas.OrderBookOut)
def get_orderbook(symbol: str):
    if symbol not in STOCKS:
        raise HTTPException(404, "Unknown symbol")
    snap = engine.depth_snapshot(symbol)
    return schemas.OrderBookOut(
        symbol=symbol,
        bids=[schemas.DepthLevel(**lvl) for lvl in snap["bids"]],
        asks=[schemas.DepthLevel(**lvl) for lvl in snap["asks"]],
        last_traded_price=snap["last_traded_price"],
    )


@app.get("/api/v1/market/ticker/{symbol}")
def get_ticker(symbol: str):
    if symbol not in STOCKS:
        raise HTTPException(404, "Unknown symbol")
    snap = engine.depth_snapshot(symbol)
    base = STOCKS[symbol]
    last = snap["last_traded_price"] or base
    return {
        "symbol": symbol,
        "last_price": last,
        "change_pct": round((last - base) / base * 100, 2),
        "best_bid": snap["bids"][0]["price"] if snap["bids"] else None,
        "best_ask": snap["asks"][0]["price"] if snap["asks"] else None,
    }


@app.get("/api/v1/market/symbols")
def list_symbols():
    return {"symbols": list(STOCKS.keys())}


# ─── User / portfolio ──────────────────────────────────────────────────────
@app.get("/api/v1/users/me/portfolio", response_model=List[schemas.PortfolioPosition])
def get_portfolio(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    positions = db.query(models.Portfolio).filter_by(user_id=user.id).filter(models.Portfolio.quantity > 0).all()
    out = []
    for p in positions:
        snap = engine.depth_snapshot(p.symbol)
        cur = snap["last_traded_price"] or p.avg_cost
        out.append(schemas.PortfolioPosition(
            symbol=p.symbol, quantity=p.quantity, avg_cost=p.avg_cost,
            current_price=cur, market_value=cur * p.quantity,
            unrealized_pnl=(cur - p.avg_cost) * p.quantity,
        ))
    return out


@app.get("/api/v1/users/me/balance", response_model=schemas.BalanceOut)
def get_balance(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return schemas.BalanceOut(
        cash_balance=user.cash_balance,
        reserved_balance=user.reserved_balance,
        available=user.cash_balance - user.reserved_balance,
    )


# ─── WebSocket market data stream ──────────────────────────────────────────
@app.websocket("/stream/{symbol}")
async def stream_symbol(websocket: WebSocket, symbol: str):
    if symbol not in STOCKS:
        await websocket.close(code=4404)
        return
    await manager.connect(symbol, websocket)
    try:
        snap = engine.depth_snapshot(symbol)
        await websocket.send_text(__import__("json").dumps({"type": "BOOK_UPDATE", **snap}))
        while True:
            await websocket.receive_text()  # keep connection alive; client doesn't need to send anything meaningful
    except WebSocketDisconnect:
        manager.disconnect(symbol, websocket)
