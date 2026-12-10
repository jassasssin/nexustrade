from __future__ import annotations

from typing import List

from selenium.webdriver.common.by import By

from .base_page import BasePage


class TradePage(BasePage):
    def wait_loaded(self) -> "TradePage":
        self.visible("trade-page")
        self.visible("order-book")
        return self

    def select_symbol(self, symbol: str) -> None:
        self.click(f"watch-{symbol}")
        self.until(lambda d: self.text("trade-symbol").startswith(symbol), f"{symbol} never became the active symbol")

    def place_market_order(self, side: str, qty: int) -> None:
        self.click(f"side-{side.lower()}")
        self.click("type-market")
        self.type("order-qty", str(qty))
        self.click("order-submit")

    def feedback(self) -> str:
        return self.text("order-feedback")

    def book_levels(self) -> int:
        return len(self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="ask-row"], [data-testid="bid-row"]'))


class OrdersPage(BasePage):
    def wait_loaded(self) -> "OrdersPage":
        self.visible("orders-page")
        return self

    def rows(self) -> List[str]:
        return [r.text for r in self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="order-row"]')]

    def statuses(self) -> List[str]:
        return [s.text.strip() for s in self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="order-status"]')]
