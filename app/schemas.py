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
