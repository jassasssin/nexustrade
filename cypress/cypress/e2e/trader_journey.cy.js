/**
 * CYP-01 - Trader journey (end to end)
 * Signs in through the real login form, places a MARKET BUY against the live matching engine, and verifies the
 * outcome in the UI (fill message, buying power, Orders page) AND independently in the backend through its REST API.
 *
 * Traceability: REQ-AUTH-01, REQ-TRADE-01, REQ-TRADE-02
 */
const TRADER = { email: "trader@nexustrade.com", password: "Trader@123", name: "Priya Shah" };
const QTY = 10;
const money = (text) => Number(text.replace(/[^0-9.]/g, ""));

describe("CYP-01 Trader journey: sign in -> place market order -> order is filled", () => {
  it("fills a market BUY against the live book and shows it everywhere", () => {
    cy.step("Open NexusTrade and sign in as the trader through the login form");
    cy.signInThroughUi(TRADER.email, TRADER.password);

    cy.step("The application shell loads for the trader (no admin-only Employees section)");
    cy.tid("app-shell").should("be.visible");
    cy.tid("user-name").should("have.text", TRADER.name);
    cy.tid("user-role").invoke("text").then((t) => expect(t.toLowerCase()).to.eq("trader"));
    cy.tid("nav-employees").should("not.exist");
    cy.step("The KPI cards count up on load - wait until they settle on the balance shown in the top bar");
    // (the top bar shows a "—" placeholder until the balance loads, so first wait for a real rupee amount)
    cy.tid("buying-power").should(($el) => expect($el.text()).to.match(/₹[\d,]+\.\d{2}/));
    cy.tid("buying-power").invoke("text").then((bp) => cy.tid("kpi-cash-value").should("have.text", bp.trim()));
    cy.screenshot("01-trader-dashboard", { capture: "viewport" });

    cy.step("Open the Trade page - the live order book fills with price levels");
    cy.tid("nav-trade").click();
    cy.tid("trade-page").should("be.visible");
    cy.get('[data-testid="ask-row"], [data-testid="bid-row"]', { timeout: 15000 }).should("have.length.at.least", 10);
    cy.screenshot("02-trade-page-live-book", { capture: "viewport" });

    cy.step("Remember the buying power (UI) and the cash balance (backend API) before trading");
    cy.tid("buying-power").invoke("text").then((t) => cy.wrap(money(t)).as("powerBefore"));
    cy.request("POST", "/api/v1/auth/login", { email: TRADER.email, password: TRADER.password }).then(({ body }) => {
      cy.wrap(body.access_token).as("token");
      cy.request({ url: "/api/v1/users/me/balance", headers: { Authorization: `Bearer ${body.access_token}` } })
        .its("body.cash_balance").as("cashBefore");
    });

    cy.step(`Place a MARKET BUY for ${QTY} shares`);
    cy.tid("side-buy").click();
    cy.tid("type-market").click();
    cy.tid("order-qty").clear().type(String(QTY));
    cy.tid("order-submit").click();

    cy.step("The engine answers FILLED");
    cy.tid("order-feedback", { timeout: 15000 }).should("contain.text", "FILLED");
    cy.tid("order-feedback").invoke("text").then((t) => cy.note(`feedback: ${t.trim()}`));
    cy.screenshot("03-order-filled", { capture: "viewport" });

    cy.step("Buying power decreased by the cost of the shares");
    cy.get("@powerBefore").then((before) => {
      cy.tid("buying-power").should(($el) => {
        expect(money($el.text()), "buying power after the buy").to.be.lessThan(before);
      });
    });

    cy.step("Open Orders & trades - the new order is listed as FILLED");
    cy.tid("nav-orders").click();
    cy.tid("orders-page").should("be.visible");
    cy.tid("order-status").first().invoke("text").then((t) => expect(t.trim().toLowerCase()).to.contain("filled"));
    cy.screenshot("04-orders-page", { capture: "viewport" });

    cy.step("Independent check: ask the backend REST API what it recorded for this trader");
    cy.get("@token").then((token) => {
      cy.get("@cashBefore").then((cashBefore) => {
        cy.request({ url: "/api/v1/users/me/balance", headers: { Authorization: `Bearer ${token}` } }).then((res) => {
          expect(res.status).to.eq(200);
          cy.note(`API cash before=${cashBefore} after=${res.body.cash_balance}`);
          expect(res.body.cash_balance, "cash after the buy").to.be.lessThan(cashBefore);
        });
      });
    });
  });
});
