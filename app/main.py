"""
NexusTrade backend — a price-time-priority matching engine with ACID settlement,
JWT authentication, an exchange-staff directory and a live market feed.

Run:
    cd frontend && npm install && npm run build && cd ..   # once, builds the web UI
    uvicorn app.main:app --port 8000                       # API + UI on http://localhost:8000

Docs:
    http://localhost:8000/docs   (FastAPI auto-generated OpenAPI UI)

Demo logins (created on first start):
    admin@nexustrade.com  / Admin@123    (admin: trading + staff directory)
    trader@nexustrade.com / Trader@123   (trader: trading only)
"""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas, execution, auth, feed, seed, market_data
from .market_data import manager, market_data_loop, seed_book, STOCKS
from .matching_engine import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("nexustrade.api")

_bg_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    models.init_db()
    db = models.SessionLocal()
    try:
        seed.ensure_seed_data(db)
    finally:
        db.close()
    feed.reset()
    for sym, base in STOCKS.items():
        seed_book(sym, base)
    for _ in range(40):          # ~40 s of simulated trading so charts and the 3D view start populated
        market_data.tick_all()
    global _bg_task
    _bg_task = asyncio.create_task(market_data_loop())
    logger.info("NexusTrade backend started. Quoting: %s", list(STOCKS.keys()))
    yield
    if _bg_task:
        _bg_task.cancel()


app = FastAPI(title="NexusTrade API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

get_db = models.get_db
get_current_user = auth.get_current_user


# ─── Health ────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "symbols": list(STOCKS.keys())}


# ─── Authentication ────────────────────────────────────────────────────────
@app.post("/api/v1/auth/register", response_model=schemas.TokenOut, status_code=201)
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    """Public sign-up. Always creates a *trader* (never an admin) with the standard starting cash,
    and signs the new user in by returning the same token payload as /auth/login."""
    problem = auth.validate_registration(payload.name, payload.email, payload.password)
    if problem:
        raise HTTPException(422, problem[1])
    email = payload.email.strip().lower()
    if db.query(models.User).filter(models.User.email == email).first():
        raise HTTPException(409, "An account with this email already exists")
    user = models.User(
        email=email, name=auth.normalize_name(payload.name), password_hash=auth.hash_password(payload.password),
        role="trader", is_active=1, cash_balance=auth.STARTING_CASH,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:           # two sign-ups for the same e-mail raced; the unique index decided
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    logger.info("Registered new trader: %s", user.email)
    return schemas.TokenOut(
        access_token=auth.create_token(user),
        expires_in=auth.TOKEN_TTL_MINUTES * 60,
        user=schemas.UserOut(id=user.id, email=user.email, name=user.name, role=user.role),
    )


@app.post("/api/v1/auth/login", response_model=schemas.TokenOut)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not email:
        raise HTTPException(422, "Email is required")
    if not auth.EMAIL_RE.match(email):
        raise HTTPException(422, "Enter a valid email address")
    if not payload.password:
        raise HTTPException(422, "Password is required")

    user = auth.authenticate(db, email, payload.password)
    if user is None:
        logger.warning("Failed login for %s", email)
        raise HTTPException(401, "Invalid email or password")

    logger.info("Login ok: %s (%s)", user.email, user.role)
    return schemas.TokenOut(
        access_token=auth.create_token(user),
        expires_in=auth.TOKEN_TTL_MINUTES * 60,
        user=schemas.UserOut(id=user.id, email=user.email, name=user.name, role=user.role),
    )


@app.get("/api/v1/auth/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(get_current_user)):
    return schemas.UserOut(id=user.id, email=user.email, name=user.name, role=user.role)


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
        try:
            q = q.filter_by(status=models.OrderStatus(status))
        except ValueError:
            raise HTTPException(400, f"Unknown status {status}")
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


# ─── Market data (REST snapshot, public) ───────────────────────────────────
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


@app.get("/api/v1/market/overview", response_model=List[schemas.MarketRow])
def market_overview():
    """One call for the whole watchlist: price, change, spread, day range and a sparkline."""
    rows = []
    for symbol, base in STOCKS.items():
        snap = engine.depth_snapshot(symbol)
        last = snap["last_traded_price"] or base
        bid = snap["bids"][0]["price"] if snap["bids"] else None
        ask = snap["asks"][0]["price"] if snap["asks"] else None
        rng = feed.day_range(symbol) or {}
        meta = feed.STOCK_META.get(symbol, {"name": symbol, "sector": "-"})
        rows.append(schemas.MarketRow(
            symbol=symbol, name=meta["name"], sector=meta["sector"],
            last_price=last, change_pct=round((last - base) / base * 100, 2),
            best_bid=bid, best_ask=ask,
            spread=round(ask - bid, 2) if bid is not None and ask is not None else None,
            high=rng.get("high"), low=rng.get("low"), volume=rng.get("volume", 0),
            spark=feed.closes(symbol, 40),
        ))
    return rows


@app.get("/api/v1/market/history/{symbol}", response_model=List[schemas.CandleOut])
def market_history(symbol: str, limit: int = Query(90, ge=10, le=360)):
    if symbol not in STOCKS:
        raise HTTPException(404, "Unknown symbol")
    return feed.candles(symbol, limit)


@app.get("/api/v1/market/book-history/{symbol}")
def book_history(symbol: str, limit: int = Query(34, ge=1, le=60)):
    """Recent order-book snapshots, newest first (drives the Market 3D liquidity landscape)."""
    if symbol not in STOCKS:
        raise HTTPException(404, "Unknown symbol")
    return feed.book_history(symbol, limit)


@app.get("/api/v1/market/tape/{symbol}", response_model=List[schemas.TapePrint])
def market_tape(symbol: str, limit: int = Query(25, ge=1, le=60)):
    if symbol not in STOCKS:
        raise HTTPException(404, "Unknown symbol")
    return feed.tape(symbol, limit)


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


@app.get("/api/v1/dashboard/summary", response_model=schemas.DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    positions = get_portfolio(db=db, user=user)
    positions_value = sum(p.market_value or 0 for p in positions)
    pnl = sum(p.unrealized_pnl or 0 for p in positions)
    count = lambda status: db.query(models.Order).filter_by(user_id=user.id, status=status).count()
    open_orders = count(models.OrderStatus.OPEN) + count(models.OrderStatus.PARTIAL)
    trades = db.query(models.Trade).filter(
        (models.Trade.buyer_id == user.id) | (models.Trade.seller_id == user.id)
    ).count()
    return schemas.DashboardSummary(
        equity=round(user.cash_balance + positions_value, 2),
        cash=round(user.cash_balance, 2),
        available=round(user.cash_balance - user.reserved_balance, 2),
        positions_value=round(positions_value, 2),
        unrealized_pnl=round(pnl, 2),
        open_orders=open_orders,
        filled_orders=count(models.OrderStatus.FILLED),
        trades=trades,
    )


# ─── Employees (exchange staff directory — admin only) ─────────────────────
def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@app.get("/api/v1/employees", response_model=List[schemas.EmployeeOut])
def list_employees(
    search: Optional[str] = Query(None, max_length=60, description="case-insensitive match on name"),
    desk: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    _: models.User = Depends(auth.require_admin),
):
    q = db.query(models.Employee)
    if search and search.strip():
        q = q.filter(models.Employee.name.ilike(_like(search.strip()), escape="\\"))
    if desk:
        q = q.filter(models.Employee.desk == desk)
    if status:
        q = q.filter(models.Employee.status == status)
    return q.order_by(models.Employee.created_at.desc(), models.Employee.name).limit(limit).all()


@app.get("/api/v1/employees/stats", response_model=schemas.EmployeeStats)
def employee_stats(db: Session = Depends(get_db), _: models.User = Depends(auth.require_admin)):
    total = db.query(models.Employee).count()
    on_leave = db.query(models.Employee).filter_by(status="On Leave").count()
    by_desk = dict(db.query(models.Employee.desk, func.count(models.Employee.id)).group_by(models.Employee.desk).all())
    return schemas.EmployeeStats(total=total, active=total - on_leave, on_leave=on_leave, by_desk=by_desk)


@app.get("/api/v1/employees/{employee_id}", response_model=schemas.EmployeeOut)
def get_employee(employee_id: str, db: Session = Depends(get_db), _: models.User = Depends(auth.require_admin)):
    emp = db.query(models.Employee).filter_by(id=employee_id).first()
    if not emp:
        raise HTTPException(404, "Employee not found")
    return emp


@app.post("/api/v1/employees", response_model=schemas.EmployeeOut, status_code=201)
def create_employee(payload: schemas.EmployeeCreate, db: Session = Depends(get_db),
                    _: models.User = Depends(auth.require_admin)):
    if db.query(models.Employee).filter(models.Employee.email == payload.email).first():
        raise HTTPException(409, "An employee with this email already exists")
    emp = models.Employee(**payload.model_dump())
    db.add(emp)
    db.commit()
    db.refresh(emp)
    logger.info("Employee added: %s (%s)", emp.name, emp.id)
    return emp


@app.patch("/api/v1/employees/{employee_id}", response_model=schemas.EmployeeOut)
def update_employee(employee_id: str, payload: schemas.EmployeeUpdate, db: Session = Depends(get_db),
                    _: models.User = Depends(auth.require_admin)):
    emp = db.query(models.Employee).filter_by(id=employee_id).first()
    if not emp:
        raise HTTPException(404, "Employee not found")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "No fields to update")
    if "email" in changes and changes["email"] != emp.email:
        clash = db.query(models.Employee).filter(
            models.Employee.email == changes["email"], models.Employee.id != emp.id).first()
        if clash:
            raise HTTPException(409, "An employee with this email already exists")
    for key, value in changes.items():
        setattr(emp, key, value)
    db.commit()
    db.refresh(emp)
    logger.info("Employee updated: %s %s", emp.id, list(changes))
    return emp


@app.delete("/api/v1/employees/{employee_id}")
def delete_employee(employee_id: str, db: Session = Depends(get_db), _: models.User = Depends(auth.require_admin)):
    emp = db.query(models.Employee).filter_by(id=employee_id).first()
    if not emp:
        raise HTTPException(404, "Employee not found")
    db.delete(emp)
    db.commit()
    return {"deleted": employee_id}


# ─── WebSocket market data stream ──────────────────────────────────────────
@app.websocket("/stream/{symbol}")
async def stream_symbol(websocket: WebSocket, symbol: str):
    if symbol not in STOCKS:
        await websocket.close(code=4404)
        return
    await manager.connect(symbol, websocket)
    try:
        snap = engine.depth_snapshot(symbol)
        await websocket.send_text(json.dumps({"type": "BOOK_UPDATE", **snap}))
        while True:
            await websocket.receive_text()  # keep connection alive; client doesn't need to send anything meaningful
    except WebSocketDisconnect:
        manager.disconnect(symbol, websocket)


# ─── Web UI ────────────────────────────────────────────────────────────────
# If the React app has been built (`cd frontend && npm install && npm run build`) the backend serves it
# itself, so the whole product is ONE process on ONE port: http://localhost:8000
# Mounted last so every API / WebSocket route above keeps priority.
_UI_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (_UI_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=_UI_DIST, html=True), name="ui")
    logger.info("Serving web UI from %s", _UI_DIST)
else:
    logger.info("frontend/dist not found - API only (run `npm run build` in frontend/ to serve the UI)")
