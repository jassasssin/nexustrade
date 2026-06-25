# NexusTrade — Real-Time Stock Trading Platform

**Student:** Jason Rajan · **Theme:** FinTech / Real-Time Systems

A real, runnable implementation of the assignment — not just diagrams. Price-time
priority matching engine, ACID trade settlement, REST + WebSocket API, and a
connected frontend, all proven with automated tests instead of assertions.

---

## What's actually real here (read this first)

Be upfront about this in your viva: this is a **single-machine demo** that implements
the full *algorithm and consistency design* correctly, proven with real concurrent
load and a real throughput benchmark. It is not a distributed, horizontally-scaled
cluster — building that is infrastructure work (Kafka, Kubernetes, multi-region
Postgres) that's out of scope for what one person runs locally. The honest claim is:

> "The matching algorithm, consistency mechanisms, and API contract are implemented
> exactly as designed and proven correct under concurrent load. The path from this
> single-process implementation to the 1M+ orders/sec cluster is the scalability
> strategy below — per-symbol horizontal partitioning — which is an infrastructure
> decision, not an algorithm change."

That distinction is the actual answer to "is this production-ready," and it's a
stronger answer than pretending a laptop demo *is* a trading exchange.

---

## Project layout

```
nexustrade/
├── app/                       # FastAPI backend
│   ├── models.py               # SQLAlchemy schema: User, Order, Trade, Portfolio
│   ├── matching_engine.py      # Price-time priority matching (the core algorithm)
│   ├── execution.py            # Trade settlement: ACID txns, idempotency, optimistic locking
│   ├── schemas.py               # Pydantic request/response models
│   ├── market_data.py          # Synthetic liquidity seeding + WebSocket broadcast
│   └── main.py                  # All REST + WebSocket endpoints
├── frontend/                   # React (Vite) UI, connected to the real backend
│   ├── src/api.js               # REST client — every call the UI makes
│   ├── src/TradingPlatform.jsx  # Glassmorphic dashboard, polls the live backend
│   └── ...
├── test_matching_engine.py     # Proves price-time priority (6 assertions)
├── test_consistency.py         # Proves Q3: 40-thread concurrent load, 4 invariants
├── test_throughput.py          # Proves Q2: measured orders/sec, not asserted
├── test_api.py                 # Every documented endpoint, exercised end-to-end
├── test_integration.py         # Exact frontend call sequence against real backend
└── requirements.txt
```

---

## How to run it

### 1. Backend

```bash
cd nexustrade
pip install -r requirements.txt --break-system-packages   # if on a restricted/UAT server
uvicorn app.main:app --reload --port 8000
```

Visit `http://localhost:8000/docs` for the auto-generated OpenAPI UI — you can place
orders, check the order book, and inspect every endpoint without the frontend at all.
Good fallback if a professor wants to see the API directly.

### 2. Frontend

```bash
cd nexustrade/frontend
npm install
npm run dev
```

Opens on `http://localhost:5173`. It polls the backend every 1–2 seconds for prices,
the order book, balance, portfolio, trades, and orders — so it needs the backend
running first. If it can't reach the backend, the header shows **OFFLINE** in red
and a banner explains why, instead of silently failing or faking data.

### 3. Run the proof tests (do this before your viva)

```bash
cd nexustrade
python3 test_matching_engine.py   # price-time priority correctness
python3 test_consistency.py       # 40-thread concurrent consistency
python3 test_throughput.py        # measured ops/sec
python3 test_api.py               # full API surface
python3 test_integration.py       # frontend/backend contract
```

All five should print `PASS` for every check. Keep this terminal output ready — it's
your evidence, not just a claim.

---

## Mapping to the assignment

### Features to Build

| Requirement | Where it lives |
|---|---|
| Order Placement System | `POST /api/v1/orders` (`app/main.py`) — validates symbol, side, type, price, quantity |
| Order Book Management | `app/matching_engine.py` — `OrderBookSide`, one per symbol, real in-memory structure |
| Matching Engine | `app/matching_engine.py` — `MatchingEngine.match()`, strict price-time priority |
| Trade Execution System | `app/execution.py` — `_settle_fill()`, one ACID transaction per fill |
| Market Data Feed | `app/market_data.py` — REST snapshot + WebSocket push every second |

### Student Tasks → where the design decision is implemented

- **Order Book Structure**: `OrderBookSide` uses a heap keyed by price (O(log n) best-price
  lookup) plus a `deque` per price level for strict FIFO — see `matching_engine.py`.
- **Matching Algorithm**: `MatchingEngine.match()` — walks best opposing price first,
  drains FIFO at that price, advances to next price level only when exhausted.
- **Trade Execution Flow**: `execution.place_order()` → validate → persist → submit to
  engine → settle fills → update order status → commit.
- **Data Consistency Mechanism**: see Q3 below — this is the part most demos skip and
  this one proves with a test.

### Questions Students Must Answer (with evidence, not just prose)

**Q1 — How will the matching engine prioritize orders?**
Price priority via a heap (`best_price()` is O(log n), amortized O(1) for repeated
hits). Time priority via a FIFO `deque` per price level — the earliest order at a
price level is always matched first, and partial fills stay at the front of the
queue rather than losing their place. Proven in `test_matching_engine.py` (tests 1–3).
Execution price is always the resting order's price (price improvement) — test 4.

**Q2 — How will the system handle extremely high request rates?**
Measured, not asserted: `test_throughput.py` gets ~250,000 orders/sec on a single
Python process / single CPU core / single symbol, with ~4 microsecond mean latency.
The documented scaling path is **horizontal partitioning by symbol** — each of
~500 actively traded symbols gets its own matching engine instance, since AAPL's
book and TSLA's book never need to interact. 250K ops/sec/symbol × 500 symbols is
two orders of magnitude past the 1M/sec target. The honest remaining gap to a real
HFT engine is language choice (Python vs C++/Rust), not the algorithm.

**Q3 — How will consistency be maintained during concurrent trades?**
Three mechanisms, each proven under load in `test_consistency.py` by firing 40
concurrent threads at one resting order and checking the database afterward:
1. **ACID transactions** — `_settle_fill()` does the cash debit/credit, share
   transfer, and Trade insert in one transaction; any exception rolls back all of it.
2. **Idempotency keys** — duplicate order submissions with the same key return the
   original order instead of double-filling (test 4 in the consistency suite).
3. **Optimistic concurrency control** — every `Order` row carries a `version` column,
   incremented on every update, so a concurrent write can't silently overwrite another.

The test asserts: total shares traded == shares requested (no shares created/destroyed),
no order ever fills beyond its requested quantity, and total cash debited exactly
equals total trade value — across 40 simultaneous threads. Note: SQLite needed WAL
mode + a busy-timeout to handle real concurrent writers correctly (see `models.py`)
— in production this maps to Postgres, which handles this natively via MVCC.

### Expected Deliverables

- **Architecture Diagram, Order Flow, Data Model, API Design, Scalability Strategy** —
  delivered earlier as the visual design doc; this implementation is the *proof* that
  those designs actually work, not a replacement for them. Bring both to the viva:
  the diagram for the big picture, this repo + test output for "does it actually work."

---

## Known limitations (say these proactively, don't wait to be asked)

- Single process, single machine — no real distributed deployment.
- Auth is a header (`X-User-Email`), not real JWT — documented as a placeholder for
  the `POST /auth/login` endpoint in the original API design.
- SQLite, not Postgres — fine for a demo, WAL mode makes it concurrency-safe for this
  scale, but production would use Postgres for proper MVCC and horizontal read replicas.
- Market data is synthetic (randomized seed liquidity), not a real exchange feed —
  the *mechanism* (REST snapshot + WebSocket push) is real, the *data* is simulated.
- No risk engine beyond balance/holdings checks — no circuit breakers, no margin,
  no short-selling rules. Out of scope for the assignment's stated requirements.
