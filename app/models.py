"""
SQLAlchemy models for the trading platform.
Mirrors the data model design: Orders, Trades, Users, Portfolios.
Uses SQLite for zero-setup local/UAT demo; swap DATABASE_URL for Postgres in production.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Enum, ForeignKey, BigInteger,
    UniqueConstraint, Index, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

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
    cash_balance = Column(Float, nullable=False, default=0.0)
    reserved_balance = Column(Float, nullable=False, default=0.0)  # locked by open buy orders
    created_at = Column(DateTime, default=utcnow)

    orders = relationship("Order", back_populates="user")
    portfolios = relationship("Portfolio", back_populates="user")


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
engine = create_engine(DATABASE_URL, connect_args=connect_args)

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


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
