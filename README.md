# NexusTrade — Real-Time Stock Exchange Simulator

**Student:** Jason Rajan · **Theme:** FinTech / Real-Time Systems · **Version 2**

A working exchange in a browser: a **price-time-priority matching engine**, **ACID trade settlement**, a live
**WebSocket order book**, **self-service sign-up** and secure sign-in (JWT + bcrypt + roles), an **employee directory**,
and a 3D trading console. It is verified by **automated tests at four levels** — algorithm, API, browser (Selenium and
Cypress) and load (JMeter) — traced back to the exam test-case sheet, run by a Jenkins pipeline, and documented in a
[defect report and traceability matrix](deliverables/README.md).

| Sign-in | Dashboard |
|---|---|
| ![login](docs/screenshots/1-login.png) | ![dashboard](docs/screenshots/2-dashboard.png) |
| **Trade terminal** | **Market 3D — live liquidity landscape** |
| ![trade](docs/screenshots/3-trade.png) | ![market 3d](docs/screenshots/4-market3d.png) |
| **Create account (live strength meter)** | |
| ![sign up](docs/screenshots/6-signup.png) | |

## What you can do in it

- **Trade** — limit & market orders against a live book; candlestick chart, market depth, trade tape, watchlist.
- **Market 3D** — every second the real order book becomes a new row of a rotating 3D landscape (bids left, asks right).
- **Dashboard** — equity / cash / P&L / open orders, five live movers, a 3D globe of trade routes, engine health.
- **Portfolio & Orders** — allocation donut, per-position P&L, filterable order history with fill progress, trade list.
- **Employees** (admin only) — staff directory: add, edit, delete (with confirmation), live search by name, desk filter, stats.
- **Sign up** — anyone can create an account at `#/register`: validated name / e-mail / password with a live strength meter,
  confirm-password, duplicate-e-mail detection, ₹10,00,000 of virtual cash, signed in immediately. Public sign-up can only
  ever create a **trader** — a client-supplied role is ignored, and admin accounts exist only as seeded data (there is no admin-creation endpoint).
- **Access control** — bcrypt-hashed passwords, signed JWT sessions, `admin` / `trader` roles enforced **server-side**.

## Run it (one process, one port)

```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..      # once - builds the web UI
uvicorn app.main:app --port 8000                          # API + UI  ->  http://localhost:8000
```

API docs: `http://localhost:8000/docs`. For UI development use `npm run dev` in `frontend/` (talks to port 8000).

| Demo account | Password | Role |
|---|---|---|
| `admin@nexustrade.com` | `Admin@123` | admin — trading + employee directory |
| `trader@nexustrade.com` | `Trader@123` | trader — trading only |
| *your own* | *you choose* | trader — use **Create account** on the sign-in page |

## Tests

### STQA deliverables at a glance

| # | Deliverable | Where | Latest result |
|---|---|---|---|
| 1 | POM framework, 6 scenarios, Selenium | [`selenium-java/`](selenium-java/README.md) (Java, TestNG) · [`tests_selenium/`](tests_selenium/README.md) (Python) | 20/20 · 43/43 |
| 2 | 1 scenario in Cypress | [`cypress/`](cypress/README.md) | 1/1 |
| 3 | 3 JMeter load scenarios | [`jmeter/`](jmeter/README.md) | 3/3 pass at default load; stress run found DEF-001 |
| 4 | Extent reports | `deliverables/reports/1-selenium-java/extent-report/` | |
| 5 | Screenshots + logging | Extent report, `…/logs/`, Cypress `screenshots/` `videos/` `logs/` | |
| 6 | Defect report | [`deliverables/Defect_Report.md`](deliverables/Defect_Report.md) / `.xlsx` | 6 defects: 5 fixed, 1 open |
| 7 | Traceability matrix | [`deliverables/Traceability_Matrix.md`](deliverables/Traceability_Matrix.md) / `.xlsx` | 19 requirements |
| 8 | Jenkins pipeline | [`Jenkinsfile`](Jenkinsfile), [`jenkins/`](jenkins/README.md) | all stages green in Docker |

One command per tool (details in each folder's README):

```bash
cd selenium-java && mvn test                                   # Selenium (Java) -> target/extent-report/ExtentReport.html
cd cypress && npm install && npm test                          # Cypress          -> reports/html/index.html
cd jmeter && ./scripts/run.sh                                  # JMeter           -> results/*-dashboard/index.html + SLA verdict
./jenkins/run_in_docker.sh                                     # the whole pipeline in Jenkins (Docker)
```

### 1. Selenium UI suite (Python) — the exam test cases (`tests_selenium/`)

```bash
pip install -r requirements.txt -r tests_selenium/requirements.txt
pytest tests_selenium            # starts backend + fresh DB + headless Chrome by itself; HEADED=1 to watch
```

Output: `tests_selenium/reports/selenium_report.html` — a test-case → result table with the steps each test executed,
the observed values and an end-of-test screenshot. Details in [`tests_selenium/README.md`](tests_selenium/README.md).

| ID | Test case | Sub-cases | Result |
|---|---|---|---|
| TC-01 | Reject login with invalid credentials | 4 | PASS |
| TC-02 | Sign in and open dashboard | 2 | PASS |
| TC-03 | Add a new employee | 1 | PASS |
| TC-04 | Search employee by name | 1 | PASS |
| TC-05 | Update employee details | 3 | PASS |
| TC-06 | Check login form validation | 9 | PASS |
| — | Additional coverage: sign-up, access control, session handling, employee edge cases, trading flow | 23 | PASS |

**43 / 43 passed** on the latest full run (~6 min; Chrome 158, Selenium 4.54). One earlier full run showed a single
Chrome `InvalidSessionId` error during setup that has not recurred in the four full runs since; its cause was not
identified. The suite was also checked the other way round: deliberately breaking the backend's name search makes TC-04
fail, and making sign-up create admins makes the sign-up test fail, each with a clear message.

### 2. Engine & API suites (Python, no browser)

```bash
python3 test_matching_engine.py   # price-time priority correctness
python3 test_consistency.py       # 40-thread concurrent load, 4 invariants (no shares created/lost, no overfill, cash == trade value)
python3 test_throughput.py        # measured orders/sec
python3 test_api.py               # every endpoint, end to end
python3 test_integration.py       # the exact call sequence the UI makes
python3 test_auth_employees.py    # 69 checks: login errors, JWT, RBAC, sign-up (validation, duplicates, role escalation,
                                  # 8-way race), employee CRUD/search, uncrossed book
```

A load test found and drove the fix of one real defect in this version: **under ~40+ simultaneous requests the database connection pool
deadlocked** (HTTP 500s, 30–60 s stalls). `get_db` in `app/models.py` now applies admission control (a semaphore sized below the pool;
excess requests wait up to 10 s, then get a clean `503 Retry-After`). Root cause, the two fixes that were tried and measured insufficient,
and the retest are in the [defect report](deliverables/Defect_Report.md) (DEF-001).

## Project layout

```
app/                       FastAPI backend
  matching_engine.py        price-time priority book (heap + FIFO deque per price), atomic market-maker requote
  execution.py              ACID settlement, idempotency keys, optimistic versioning
  auth.py                   bcrypt + JWT, sign-up validation rules, current-user / admin dependencies
  models.py  schemas.py     SQLAlchemy models (User, Employee, Order, Trade, Portfolio) + Pydantic schemas
  market_data.py  feed.py   simulated market maker, candles, tape, order-book history, WebSocket broadcast
  seed.py                   demo users + 14 employees
  main.py                   REST + WebSocket API, and serves frontend/dist
frontend/                  React 18 + Vite + three.js, plain-CSS design system, stable data-testid hooks
selenium-java/             Selenium 4 + TestNG + Page Objects + ExtentReports + Log4j2 (exam scenarios TC-01 … TC-06)
cypress/                   Cypress end-to-end scenario (trader journey) + mochawesome report, screenshots, video
jmeter/                    3 JMeter load plans, runner, SLA + integrity checks, results
tests_selenium/            pytest + Selenium (Page Objects, explicit waits, HTML traceability report) - 43 tests
test_*.py                  engine / API / consistency / throughput / auth suites
Jenkinsfile  jenkins/      CI pipeline + Docker image/runner that executes it
deliverables/              defect report, traceability matrix, final reports, evidence, generator scripts
```

## How the assignment questions are answered

**Q1 — Order priority.** Price priority via a heap (best price in O(log n)); time priority via a FIFO deque per
price level, so partial fills keep their place. Execution price is the resting order's price. Proven in
`test_matching_engine.py`.

**Q2 — High request rates.** Measured, not asserted: `test_throughput.py` processes 200,000 orders against a
10,000-level book on **one Python process, one core, one symbol** — **616,000 orders/sec (1.6 µs mean)** on the final
run; earlier runs on the same machine ranged up to about 800,000, so expect roughly 0.6–0.8 M depending on load. The
scaling path is horizontal partitioning by symbol (AAPL's book never interacts with TSLA's); the remaining gap to a
production engine is language choice, not the algorithm.

**Q3 — Consistency under concurrency.** (1) every fill settles in one ACID transaction; (2) idempotency keys make
duplicate submissions return the original order; (3) a `version` column gives optimistic concurrency control.
`test_consistency.py` fires 40 threads at one resting order and checks the database afterwards.

## What is real, and what is not

- **Real:** the matching algorithm, settlement transactions, auth (hashed passwords, signed tokens, server-side role
  checks), the REST/WebSocket contract, and all the tests above.
- **Simulated:** market data. A built-in market maker quotes five symbols and random-walks the mid price; the
  *mechanism* (REST snapshot + WebSocket push) is real, the *prices* are synthetic. The market maker re-quotes through
  the matching engine, so the book can never cross.
- **Single machine, SQLite (WAL).** Production would use Postgres and one engine process per symbol.
- No risk engine beyond balance/holdings checks (no margin, circuit breakers or short selling), and the demo passwords
  are intentionally public.
- Sign-up has **no e-mail verification, CAPTCHA or rate limiting**, there is no password reset or refresh token, and
  accounts cannot be deleted from the UI — fine for a demo, required before real use. The `/auth/register` response
  also reveals whether an e-mail is already registered (needed to show "already exists"; login does not leak this).
