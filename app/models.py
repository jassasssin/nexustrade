"""
SQLAlchemy models for the trading platform.
Mirrors the data model design: Orders, Trades, Users, Portfolios.
Uses SQLite for zero-setup local/UAT demo; swap DATABASE_URL for Postgres in production.
"""
from __future__ import annotations

import asyncio
import enum
import uuid
import weakref
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Date, Enum, ForeignKey, BigInteger,
    UniqueConstraint, Index, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from fastapi import HTTPException   # only for the 503 raised by get_db() under overload

Base = declarative_base()


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Side(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, enum.Enum):
    LIMIT = "LIMIT"
    MARKET = "MARKET"


class OrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    OPEN = "OPEN"
    PARTIAL = "PARTIAL"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=new_id)
    email = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=True)
    password_hash = Column(String, nullable=True)        # null => cannot log in (system accounts)
    role = Column(String, nullable=False, default="trader")   # "admin" | "trader"
    is_active = Column(Integer, nullable=False, default=1)
    cash_balance = Column(Float, nullable=False, default=0.0)
    reserved_balance = Column(Float, nullable=False, default=0.0)  # locked by open buy orders
    created_at = Column(DateTime, default=utcnow)

    orders = relationship("Order", back_populates="user")
    portfolios = relationship("Portfolio", back_populates="user")


class Employee(Base):
    """Exchange staff directory (traders, risk, compliance, engineering ...)."""
    __tablename__ = "employees"

    id = Column(String, primary_key=True, default=new_id)
    name = Column(String(60), nullable=False, index=True)
    email = Column(String, unique=True, nullable=False)
    position = Column(String(40), nullable=False)
    desk = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="Active")
    phone = Column(String(20), nullable=True)
    joined_on = Column(Date, nullable=False, default=lambda: utcnow().date())
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    symbol = Column(String(10), nullable=False)
    side = Column(Enum(Side), nullable=False)
    type = Column(Enum(OrderType), nullable=False)
    price = Column(Float, nullable=True)  # null for MARKET orders
    quantity = Column(BigInteger, nullable=False)
    filled_qty = Column(BigInteger, nullable=False, default=0)
    status = Column(Enum(OrderStatus), nullable=False, default=OrderStatus.PENDING)
    version = Column(Integer, nullable=False, default=0)  # optimistic concurrency control
    idempotency_key = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="orders")

    __table_args__ = (
        UniqueConstraint("idempotency_key", "user_id", name="uq_order_idempotency"),
        Index("ix_orders_symbol_status", "symbol", "status"),
        Index("ix_orders_user_created", "user_id", "created_at"),
    )


class Trade(Base):
    __tablename__ = "trades"

    id = Column(String, primary_key=True, default=new_id)
    # NOTE: intentionally NOT a hard ForeignKey to orders.id. Synthetic market-maker
    # liquidity (seeded directly into the in-memory matching engine for demo order-book
    # depth) produces trades with a synthetic counterparty order id that has no row in
    # `orders`. A real production system would back ALL liquidity - including market-maker
    # quotes - with real Order rows (see market_data.py seed_book), making this a true FK;
    # we keep it a plain indexed string here so the demo's synthetic depth doesn't require
    # a full fake-order-row pipeline just to render a populated order book.
    buy_order_id = Column(String, nullable=False, index=True)
    sell_order_id = Column(String, nullable=False, index=True)
    buyer_id = Column(String, ForeignKey("users.id"), nullable=False)
    seller_id = Column(String, ForeignKey("users.id"), nullable=False)
    symbol = Column(String(10), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(BigInteger, nullable=False)
    executed_at = Column(DateTime, default=utcnow)

    __table_args__ = (
        Index("ix_trades_symbol_time", "symbol", "executed_at"),
    )


class Portfolio(Base):
    __tablename__ = "portfolios"

    user_id = Column(String, ForeignKey("users.id"), primary_key=True)
    symbol = Column(String(10), primary_key=True)
    quantity = Column(BigInteger, nullable=False, default=0)
    avg_cost = Column(Float, nullable=False, default=0.0)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="portfolios")


# ─── Engine / session setup ───────────────────────────────────────────────
import os
from sqlalchemy import event

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./nexustrade.db")

# SQLite-specific: with the default rollback-journal mode, concurrent writers from
# multiple threads/connections will throw "database is locked" under any real load.
# WAL (write-ahead log) mode allows one writer + many concurrent readers without
# blocking, and a busy_timeout makes a writer retry instead of failing immediately
# when it does momentarily contend with another writer. This is the standard fix
# for "SQLite + concurrency" - production would use Postgres instead (see
# scalability strategy doc), where row-level locking (SELECT ... FOR UPDATE) and
# MVCC handle this natively.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# Connection pool + admission control  (defect DEF-001, found by the JMeter stress run).
# Root cause: FastAPI runs sync endpoints, the validation/serialisation of their response AND the clean-up of
# `yield` dependencies in one thread pool of 40 workers. A request keeps its pooled connection until that clean-up
# has run - so under a burst, connections are held by requests that are queued behind handlers which are themselves
# blocked waiting for a connection. The pool deadlocks until `pool_timeout`: 100 simultaneous logins -> 5 succeeded,
# the rest HTTP 500 ("QueuePool limit ... reached") or hung. A bigger pool only moves the cliff.
# Fix: (1) a pool with headroom and (2) admission control in get_db() - at most DB_SLOTS requests may hold a session
# at any moment (DB_SLOTS < pool capacity), the rest wait in the event loop holding neither a thread nor a connection,
# so work that is already admitted can always finish. Beyond DB_WAIT seconds of waiting the client gets 503 + Retry-After
# instead of a hang. (In-memory SQLite uses its own pool type, which takes no pool arguments.)
_in_memory_sqlite = DATABASE_URL == "sqlite://" or ":memory:" in DATABASE_URL
POOL_SIZE = int(os.getenv("NEXUS_DB_POOL_SIZE", "20"))
MAX_OVERFLOW = int(os.getenv("NEXUS_DB_MAX_OVERFLOW", "40"))
# 10 connections are left over for background work (market maker, WebSocket feed) that uses SessionLocal() directly
DB_SLOTS = max(1, int(os.getenv("NEXUS_DB_SLOTS", str(POOL_SIZE + MAX_OVERFLOW - 10))))
DB_WAIT = float(os.getenv("NEXUS_DB_WAIT_SECONDS", "10"))
_pool_args = {}
if not _in_memory_sqlite:
    _pool_args = {"pool_size": POOL_SIZE, "max_overflow": MAX_OVERFLOW,
                  "pool_timeout": int(os.getenv("NEXUS_DB_POOL_TIMEOUT", "10"))}
engine = create_engine(DATABASE_URL, connect_args=connect_args, **_pool_args)

if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def _add_missing_columns():
    """Additive, idempotent migration: older nexustrade.db files predate login support."""
    from sqlalchemy import inspect, text
    wanted = {
        "users": {
            "name": "VARCHAR",
            "password_hash": "VARCHAR",
            "role": "VARCHAR NOT NULL DEFAULT 'trader'",
            "is_active": "INTEGER NOT NULL DEFAULT 1",
        }
    }
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, cols in wanted.items():
            if table not in insp.get_table_names():
                continue
            have = {c["name"] for c in insp.get_columns(table)}
            for col, ddl in cols.items():
                if col not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))


_slots_by_loop: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


def _db_slots() -> asyncio.Semaphore:
    """One semaphore per running event loop (created lazily, so it binds to the loop that actually serves requests)."""
    loop = asyncio.get_running_loop()
    sem = _slots_by_loop.get(loop)
    if sem is None:
        sem = _slots_by_loop[loop] = asyncio.Semaphore(DB_SLOTS)
    return sem


async def get_db():
    """One database session per request, with admission control (see the note above the engine).

    `async def` on purpose: both the waiting for a slot and the clean-up run on the event loop, never in the
    worker thread pool, so neither can be starved by blocked handlers."""
    slots = _db_slots()
    try:
        await asyncio.wait_for(slots.acquire(), timeout=DB_WAIT)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=503, detail="Server is busy, please retry shortly", headers={"Retry-After": "2"})
    try:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    finally:
        slots.release()
