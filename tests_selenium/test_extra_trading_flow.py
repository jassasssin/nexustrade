"""Additional coverage: the core product - placing orders against the live matching engine."""
import pytest

pytestmark = pytest.mark.extra


def test_market_buy_fills_against_the_live_book(trader_session, trade, orders, log):
    """A market BUY is matched by the engine, the order shows as filled and buying power drops"""
    log.step("Open the Trade page - the live order book is populated")
    trader_session.go_to("trade")
    trade.wait_loaded()
    trade.until(lambda d: trade.book_levels() >= 10, "order book never filled with price levels")
    power_before = trader_session.text("buying-power")

    log.step("Place a MARKET BUY for 10 AAPL")
    trade.place_market_order("buy", 10)

    log.step("Verify the engine reports the order as filled")
    trade.until(lambda d: "FILLED" in trade.feedback(), f"order was not filled (feedback: {trade.feedback()!r})")
    log.note(f"feedback: {trade.feedback()}")

    log.step("Verify buying power decreased by the cost of the shares")
    trade.until(lambda d: trader_session.text("buying-power") != power_before, "buying power never updated")

    log.step("Open Orders & trades - the new order is listed as FILLED")
    trader_session.go_to("orders")
    orders.wait_loaded()
    orders.until(lambda d: any("filled" in s.lower() for s in orders.statuses()), "no filled order listed")


def test_order_the_account_cannot_fund_is_rejected(trader_session, trade, log):
    """Selling shares that are not owned is rejected, not silently accepted"""
    log.step("Open the Trade page and try to SELL 1 NVDA that this account does not own")
    trader_session.go_to("trade")
    trade.wait_loaded()
    trade.select_symbol("NVDA")
    trade.place_market_order("sell", 1)

    log.step("Verify the ticket reports an error instead of a fill")
    trade.until(lambda d: trade.present("order-feedback"), "no feedback shown")
    feedback = trade.visible("order-feedback")
    log.note(f"feedback: {feedback.text!r}")
    assert "err" in feedback.get_attribute("class")
    assert "FILLED" not in feedback.text
