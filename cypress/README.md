# Cypress — one end-to-end scenario

Deliverable **2**: *"Automate 1 scenario using Cypress."* The scenario is the product's core journey (spec `cypress/e2e/trader_journey.cy.js`, id **CYP-01**):

1. open NexusTrade and **sign in as the trader through the real login form**;
2. the shell loads for a *trader* (name, role chip, **no** admin-only Employees tab) and the KPI cards settle on the balance shown in the top bar;
3. open **Trade** — the live order book fills with price levels;
4. place a **MARKET BUY for 10 shares**;
5. the engine answers **FILLED**; buying power drops;
6. open **Orders** — the new order is listed as FILLED;
7. **independent check against the backend REST API**: the trader's cash balance is strictly lower than before.

## Run

```bash
cd cypress
npm install
npm test                              # starts the backend on a free port (fresh database), runs Cypress headless, builds the report
BASE_URL=http://127.0.0.1:8000 npm test   # test an already running app instead
CYPRESS_BROWSER=electron npm test         # default is Chrome; Electron needs no installed browser
npm run open                              # interactive runner
```

Needs Node 20+, Python 3 with the app's `requirements.txt` (the runner launches `uvicorn`), and Chrome (or `CYPRESS_BROWSER=electron`).

## Re-running

Use `npm test` (it starts its own app on a free port with a fresh database). Don't experiment with `npx cypress run` and the main config:
Cypress deletes the previous screenshots and videos at the start of every run.

## Evidence

| What | Where |
|---|---|
| **HTML report** (mochawesome; the 4 screenshots are embedded in the test, plus a link to the video) | `reports/html/index.html` |
| **Screenshots** (1440×900) | `screenshots/trader_journey.cy.js/` |
| **Video** of the run | `videos/trader_journey.cy.js.mp4` |
| **Log** (every step, timestamped; also printed during the run) | `logs/cypress-run.log` |
| Results JSON (read by the traceability matrix) | `reports/cypress-results.json` |

## Notes and checks

* **It can fail.** Against a copy of the app in which the buyer is never debited, the same spec fails with
  `buying power after the buy: expected 1000000 to be below 1000000`.
* Custom commands in `cypress/support/e2e.js`: `cy.step()` (logs to the Cypress command log *and* to `logs/cypress-run.log`), `cy.tid()` (data-testid), `cy.signInThroughUi()`.
* Two things that look like test bugs but were real findings while building it: the dashboard's KPI cards *count up* on load, so a screenshot taken
  too early showed ₹428.51 — the test now waits until the card equals the buying-power chip; and headless Chrome's default window is smaller than the
  1440×900 viewport, which clipped screenshots at 1280 px — fixed with `--window-size`.
* Browser flags disable Chrome's password manager / leak-detection dialog, which otherwise swallows all input after signing in with a well-known password.
