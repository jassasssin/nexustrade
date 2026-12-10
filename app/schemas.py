from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class OrderCreate(BaseModel):
    symbol: str = Field(..., examples=["AAPL"])
    side: str = Field(..., pattern="^(BUY|SELL)$")
    type: str = Field(..., pattern="^(LIMIT|MARKET)$")
    price: Optional[float] = Field(None, gt=0)
    quantity: int = Field(..., gt=0)
    idempotency_key: Optional[str] = None


class OrderOut(BaseModel):
    id: str
    user_id: str
    symbol: str
    side: str
    type: str
    price: Optional[float]
    quantity: int
    filled_qty: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

    @staticmethod
    def from_model(o) -> "OrderOut":
        return OrderOut(
            id=o.id, user_id=o.user_id, symbol=o.symbol, side=o.side.value, type=o.type.value,
            price=o.price, quantity=o.quantity, filled_qty=o.filled_qty, status=o.status.value,
            created_at=o.created_at,
        )


class TradeOut(BaseModel):
    id: str
    symbol: str
    price: float
    quantity: int
    side: str  # relative to the requesting user: BUY or SELL
    executed_at: datetime


class DepthLevel(BaseModel):
    price: float
    qty: int
    orders: int


class OrderBookOut(BaseModel):
    symbol: str
    bids: List[DepthLevel]
    asks: List[DepthLevel]
    last_traded_price: Optional[float]


class PortfolioPosition(BaseModel):
    symbol: str
    quantity: int
    avg_cost: float
    current_price: Optional[float] = None
    market_value: Optional[float] = None
    unrealized_pnl: Optional[float] = None


class BalanceOut(BaseModel):
    cash_balance: float
    reserved_balance: float
    available: float


class ErrorOut(BaseModel):
    error: str
    detail: str


# ─── Auth ──────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    email: str = Field(..., max_length=120)
    password: str = Field(..., max_length=128)


class RegisterRequest(BaseModel):
    """Public sign-up. There is deliberately NO role field: new accounts are always traders."""
    name: str = Field(..., max_length=80)
    email: str = Field(..., max_length=120)
    password: str = Field(..., max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    name: Optional[str] = None
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


# ─── Employees (exchange staff directory) ──────────────────────────────────
import re
from datetime import date
from typing import Literal

from pydantic import field_validator

POSITIONS = ["Head of Desk", "Senior Trader", "Trader", "Market Maker", "Risk Analyst",
             "Compliance Officer", "Quant Developer", "Software Engineer", "Operations Analyst"]
DESKS = ["Equities", "Derivatives", "Risk", "Compliance", "Technology", "Operations"]
STATUSES = ["Active", "On Leave"]

PositionT = Literal["Head of Desk", "Senior Trader", "Trader", "Market Maker", "Risk Analyst",
                    "Compliance Officer", "Quant Developer", "Software Engineer", "Operations Analyst"]
DeskT = Literal["Equities", "Derivatives", "Risk", "Compliance", "Technology", "Operations"]
StatusT = Literal["Active", "On Leave"]

_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,59}$")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{6,18}$")


def _check_name(v: str) -> str:
    v = " ".join(v.split())
    if not _NAME_RE.match(v):
        raise ValueError("Name must be 2-60 characters (letters, spaces, . ' -)")
    return v


def _check_email(v: str) -> str:
    v = v.strip().lower()
    if not _EMAIL_RE.match(v):
        raise ValueError("Enter a valid email address")
    return v


def _check_phone(v: Optional[str]) -> Optional[str]:
    if v is None or v.strip() == "":
        return None
    v = v.strip()
    if not _PHONE_RE.match(v):
        raise ValueError("Enter a valid phone number")
    return v


class EmployeeCreate(BaseModel):
    name: str
    email: str
    position: PositionT
    desk: DeskT
    status: StatusT = "Active"
    phone: Optional[str] = None

    @field_validator("name")
    @classmethod
    def _n(cls, v):
        return _check_name(v)

    @field_validator("email")
    @classmethod
    def _e(cls, v):
        return _check_email(v)

    @field_validator("phone")
    @classmethod
    def _p(cls, v):
        return _check_phone(v)


class EmployeeUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    position: Optional[PositionT] = None
    desk: Optional[DeskT] = None
    status: Optional[StatusT] = None
    phone: Optional[str] = None

    @field_validator("name")
    @classmethod
    def _n(cls, v):
        return _check_name(v) if v is not None else v

    @field_validator("email")
    @classmethod
    def _e(cls, v):
        return _check_email(v) if v is not None else v

    @field_validator("phone")
    @classmethod
    def _p(cls, v):
        return _check_phone(v) if v is not None else v


class EmployeeOut(BaseModel):
    id: str
    name: str
    email: str
    position: str
    desk: str
    status: str
    phone: Optional[str] = None
    joined_on: date
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class EmployeeStats(BaseModel):
    total: int
    active: int
    on_leave: int
    by_desk: dict


# ─── Market / dashboard ────────────────────────────────────────────────────
class CandleOut(BaseModel):
    t: int
    o: float
    h: float
    l: float
    c: float
    v: int


class TapePrint(BaseModel):
    t: float
    price: float
    qty: int
    side: str
    source: str


class MarketRow(BaseModel):
    symbol: str
    name: str
    sector: str
    last_price: float
    change_pct: float
    best_bid: Optional[float] = None
    best_ask: Optional[float] = None
    spread: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    volume: int = 0
    spark: List[float] = []


class DashboardSummary(BaseModel):
    equity: float
    cash: float
    available: float
    positions_value: float
    unrealized_pnl: float
    open_orders: int
    filled_orders: int
    trades: int
