# Defect Report - NexusTrade

_Generated 10 Dec 2026, 00:03. Environment: macOS (Apple silicon, 10 cores) | Python 3.12 + FastAPI + SQLAlchemy (SQLite, WAL), uvicorn 1 worker | Chrome 158 headless | Selenium 4.54 (Python + Java 17 / TestNG 7.12) | Cypress 16.5.1 | JMeter 5.6.3_

## 1. Summary

6 defects: **2 Critical**, **3 High**, **1 Medium** - 5 Fixed - Verified, 1 Open - known limitation.

Defects DEF-002 .. DEF-005 were found in the **original v1 project** (re-verified by running the original code from git); they were fixed in the v2 upgrade and re-tested on the current code. DEF-001 and DEF-006 were found on v2 by the JMeter stress run and an exploratory security probe.

| ID | Title | Severity | Priority | Status | Found by |
|---|---|---|---|---|---|
| DEF-001 | Database connection-pool deadlock: a burst of ~40+ simultaneous requests makes login/order APIs fail with HTTP 500 or hang for 30-60 s | Critical | P1 | Fixed - Verified | JMeter stress run (LT-01, LT-02 at 100 users); reproduced with burst script; root-caused with thread dump |
| DEF-002 | Authentication bypass: identity is taken from the ?x_user_email= query parameter - no password, no token; unknown e-mails auto-create funded accounts | Critical | P1 | Fixed - Verified | Exploratory API testing of the original code (project-selection review) |
| DEF-003 | Order book becomes crossed (best bid above best ask) within seconds of start-up | High | P1 | Fixed - Verified | Exploratory testing - sampling the live order book |
| DEF-004 | Order book grows without bound (memory leak / self-inflicted denial of service) | High | P2 | Fixed - Verified | Exploratory testing - in-process soak of the market maker |
| DEF-005 | A resting order that has been completely filled still shows status OPEN | High | P2 | Fixed - Verified | Exploratory testing - two-trader scenario |
| DEF-006 | No rate limiting or lock-out on login and sign-up: unlimited password guesses and unlimited account creation | Medium | P3 | Open - known limitation | Exploratory security probe |

## 2. Severity / priority legend

- **Critical** - data loss, security bypass or service outage; **High** - wrong results in a core flow; **Medium** - weakness that needs an attacker or unusual conditions; **Low** - cosmetic.
- **P1** fix immediately, **P2** next release, **P3** schedule.


## DEF-001 - Database connection-pool deadlock: a burst of ~40+ simultaneous requests makes login/order APIs fail with HTTP 500 or hang for 30-60 s

| Field | Value |
|---|---|
| Severity / Priority | Critical / P1 |
| Status | Fixed - Verified |
| Module | Backend / persistence (app/models.py: engine + get_db) |
| Found in | v2 (current build) |
| Found by | JMeter stress run (LT-01, LT-02 at 100 users); reproduced with burst script; root-caused with thread dump |
| Covered by | JMeter LT-01, LT-02 (stress configuration); deliverables/tools/burst_login.py |

**Steps to reproduce**

1. Start the backend on a fresh database (default bcrypt cost).
2. Send 100 simultaneous POST /api/v1/auth/login with valid credentials (python3 deliverables/tools/burst_login.py <app root> 100  -  or run the JMeter stress configuration, 100 users).
3. Watch the responses and the server log.


**Expected:** All 100 requests succeed (slower under load) - or the excess is rejected quickly with 503 - and the service recovers immediately.


**Actual:** Burst of 100 (saved run): 38 requests returned HTTP 500 with 'sqlalchemy.exc.TimeoutError: QueuePool limit of size 5 overflow 10 reached', the others took ~31 s. (Earlier live run: 5 OK / 39 x HTTP 500 / 56 hung >60 s.)
JMeter stress BEFORE the fix: LT-01 68 % errors (avg 13.8 s); LT-02 100 % errors (6,100 of 6,100 requests timed out at 20 s). The server process stayed up and the read-only market-data scenario LT-03 then completed with 0 errors - the failure was confined to the database-backed endpoints.


**Root cause:** Thread dump 3 s into the burst: all 40 worker threads blocked in pool.checkout (authenticate <- login) while the pool sat pinned at 15/15 connections for 45+ s. FastAPI runs sync endpoints, the serialisation of their response and the clean-up of 'yield' dependencies (get_db) in one 40-thread pool. A request keeps its connection until that clean-up runs; the clean-up queues behind handlers that are themselves waiting for a connection -> circular wait until pool_timeout. Two tempting fixes were tried and MEASURED: a bigger pool only moved the cliff (100 simultaneous OK, 200 still failed 78), and making get_db async without admission control was worse (deadlock already at 100).


**Fix:** app/models.py: pool headroom (20 + 40) plus admission control - get_db() is async and takes a per-event-loop semaphore (DB_SLOTS = 50, below the pool capacity of 60). Waiting requests wait on the event loop holding neither a thread nor a connection, so admitted work can always finish; after 10 s of waiting the client gets 503 + Retry-After. All sizes are environment variables (NEXUS_DB_POOL_SIZE / _MAX_OVERFLOW / _SLOTS / _WAIT_SECONDS).


**Retest:** Burst 100 / 200 / 400: all HTTP 200 in 2.1 / 4.2 / 8.4 s. Burst 1000: 566 x 200 + 434 x clean 503, zero QueuePool errors, peak connections <= 49 of 60. JMeter stress AFTER the fix: LT-01 0 errors, LT-02 0 errors (6,100 requests, 339 req/s), LT-03 0 errors. Default load: login avg 209-217 ms vs 205-208 ms before (no measurable overhead). Post-load integrity check: books uncrossed. Regression after the fix: backend suites 6/6, Python Selenium 43/43, Java Selenium 20/20, Cypress 1/1.


**Residual risk:** Beyond ~500 simultaneous new requests some are answered 503 by design (documented). Login throughput itself is capped by bcrypt (see observation OBS-1).


**Evidence:** `evidence/DEF-001-connection-pool-deadlock/before_fix_burst.txt`; `evidence/DEF-001-connection-pool-deadlock/root_cause_before_fix.txt`; `evidence/DEF-001-connection-pool-deadlock/after_fix_burst.txt`; `evidence/DEF-001-connection-pool-deadlock/jmeter_stress_BEFORE_fix_SUMMARY.md`; `evidence/DEF-001-connection-pool-deadlock/jmeter_stress_AFTER_fix_SUMMARY.md`


## DEF-002 - Authentication bypass: identity is taken from the ?x_user_email= query parameter - no password, no token; unknown e-mails auto-create funded accounts

| Field | Value |
|---|---|
| Severity / Priority | Critical / P1 |
| Status | Fixed - Verified |
| Module | Backend / authentication |
| Found in | v1 (original project) |
| Found by | Exploratory API testing of the original code (project-selection review) |
| Covered by | test_auth_employees.py; Selenium TC-01, TC-06; extra registration tests |

**Steps to reproduce**

1. Start the ORIGINAL v1 code.
2. POST /api/v1/orders?x_user_email=alice@example.com (no credentials) - order is created as alice.
3. GET /api/v1/orders?x_user_email=alice@example.com - alice's orders are returned to anyone.
4. GET /api/v1/users/me/balance?x_user_email=mallory@example.com for an e-mail that never registered.


**Expected:** 401 Unauthorized for every request without valid credentials; no account is created implicitly.


**Actual:** Order created (201) and alice's orders readable (200) with only a URL parameter; the documented X-User-Email header was ignored; the invented e-mail got a brand-new account with a free Rs 10,00,000 balance.


**Root cause:** v1 identified callers by a client-supplied query parameter and created users on first sight; there was no credential check at all.


**Fix:** v2: bcrypt password hashes, signed JWT bearer tokens, role-based access (admin / trader), explicit sign-up; the query parameter is ignored.


**Retest:** Same four calls on v2: HTTP 401 x 4, login as an invented e-mail 401, real token 200 (retest_output.txt). test_auth_employees.py: 69 checks pass (incl. role escalation and token tampering). Selenium TC-01 / TC-06 and Python sign-up tests pass.


**Residual risk:** -


**Evidence:** `evidence/v1-defects/v1_probe1_auth_and_book.txt`; `evidence/v2-retest/retest_output.txt`


## DEF-003 - Order book becomes crossed (best bid above best ask) within seconds of start-up

| Field | Value |
|---|---|
| Severity / Priority | High / P1 |
| Status | Fixed - Verified |
| Module | Market simulator / order book |
| Found in | v1 (original project) |
| Found by | Exploratory testing - sampling the live order book |
| Covered by | test_matching_engine.py; JMeter post-load integrity check |

**Steps to reproduce**

1. Start the ORIGINAL v1 code.
2. GET /api/v1/market/orderbook/AAPL at t = 0, 10, 20, 30 s and compare best bid with best ask.


**Expected:** best bid < best ask at all times (a crossed book means trades should already have happened).


**Actual:** t=0 s 185.31 / 185.66 (valid); t=10 s best bid 185.31 > best ask 184.66 (CROSSED) and it stayed crossed at 20 s and 30 s.


**Root cause:** v1 seed_book() inserted the market maker's quotes straight into the book (book.bids.add / book.asks.add) - bypassing the matching step - around a drifting reference price while the older quotes stayed, so a fresh bid could sit above an older ask.


**Fix:** v2 engine.requote(): under the engine lock it removes the maker's previous quotes and submits the new ones THROUGH match(), so a quote that would cross a resting order trades with it instead of sitting on top of it.


**Retest:** Same 30 s sampling on v2: never crossed (spread ~0.08). JMeter post-load integrity check: all five symbols uncrossed after both load runs (9,620 and 55,100 requests).


**Residual risk:** -


**Evidence:** `evidence/v1-defects/v1_probe1_auth_and_book.txt`; `evidence/v2-retest/retest_output.txt`


## DEF-004 - Order book grows without bound (memory leak / self-inflicted denial of service)

| Field | Value |
|---|---|
| Severity / Priority | High / P2 |
| Status | Fixed - Verified |
| Module | Market simulator / order book |
| Found in | v1 (original project) |
| Found by | Exploratory testing - in-process soak of the market maker |
| Covered by | test_consistency.py; retest script |

**Steps to reproduce**

1. Import the ORIGINAL v1 market maker, seed the books.
2. Run its once-per-second re-seed 60, 600 and 3,600 times (1 min, 10 min, 1 h of production time).
3. Count resting orders on AAPL.


**Expected:** A bounded book (one quote ladder, ~16 resting orders).


**Actual:** 16 -> 376 (1 min) -> 3,616 (10 min) -> 21,616 resting orders (1 h); price levels 16 -> 3,339.


**Root cause:** v1 reseed_all() ('top up depth without full reset') adds 3 levels x 2 sides = 6 orders per symbol every second and never removes the old ones: 16 + 6 x 60 = 376 after one minute, exactly as measured.


**Fix:** v2 tick_all() replaces the maker's whole ladder every tick via engine.requote() (old quotes removed, new ones matched/placed), so the book stays at one ladder.


**Retest:** Same soak on v2: 16 resting orders / 16 levels at start, after 1 min, 10 min and 60 min.


**Residual risk:** -


**Evidence:** `evidence/v1-defects/v1_probe2_book_growth.txt`; `evidence/v2-retest/retest_output.txt`


## DEF-005 - A resting order that has been completely filled still shows status OPEN

| Field | Value |
|---|---|
| Severity / Priority | High / P2 |
| Status | Fixed - Verified |
| Module | Order execution |
| Found in | v1 (original project) |
| Found by | Exploratory testing - two-trader scenario |
| Covered by | test_matching_engine.py; test_consistency.py; Cypress CYP-01 |

**Steps to reproduce**

1. Alice rests a LIMIT BUY of 5 just below the best ask.
2. Bob market-buys 5, then market-sells 5 (his sell hits Alice's bid).
3. GET Alice's order.


**Expected:** Alice's order reads FILLED with filled_qty 5/5.


**Actual:** Bob's sell reports FILLED, but Alice's order afterwards: status=OPEN filled_qty=5/5 (inconsistent; UI would offer to cancel a completed order).


**Root cause:** v1 _settle_fill() raised filled_qty on BOTH orders, but place_order() only recomputed the status (OPEN / PARTIAL / FILLED) of the incoming order, so the resting counter-party kept status OPEN while its filled_qty reached 5/5.


**Fix:** v2 _settle_fill() sets status FILLED / PARTIAL on both orders of every trade (execution.py), next to the optimistic-lock version bump.


**Retest:** Same scenario on v2: Alice's order = FILLED 5/5. test_consistency.py (40-thread load) confirms shares/cash conserved and no overfill.


**Residual risk:** -


**Evidence:** `evidence/v1-defects/v1_probe3_order_status.txt`; `evidence/v2-retest/retest_output.txt`


## DEF-006 - No rate limiting or lock-out on login and sign-up: unlimited password guesses and unlimited account creation

| Field | Value |
|---|---|
| Severity / Priority | Medium / P3 |
| Status | Open - known limitation |
| Module | Backend / authentication |
| Found in | v2 (current build) |
| Found by | Exploratory security probe |
| Covered by | none yet (REQ-SEC-03 uncovered by design until fixed) |

**Steps to reproduce**

1. POST /api/v1/auth/login 60 times in a row with wrong passwords for admin@nexustrade.com.
2. Log in with the correct password.
3. POST /api/v1/auth/register 30 times in a row.


**Expected:** After a small number of failures the account / client is throttled (HTTP 429 + Retry-After) or temporarily locked; bulk sign-ups are throttled.


**Actual:** All 60 wrong attempts answered 401 within 0.1 s, the correct password still worked (no lock-out), and 30 sign-ups in 0.0 s all returned 201.


**Root cause:** No attempt counter or limiter exists; bcrypt cost is the only (weak) brake.


**Fix:** Not implemented. Recommended: sliding-window limiter keyed by (e-mail, client IP) - e.g. 5 failures / 15 min -> 429 - plus a per-IP sign-up limit; configurable and switched off for the automated suites.


**Retest:** n/a - open. Accepted for the exam scope; a naive lock-out would break the negative-login tests (TC-01, LT-01), so the thresholds need a deliberate decision.


**Residual risk:** A known, documented gap - disclose it, do not hide it.


**Evidence:** `evidence/open-issues/DEF-006_login_bruteforce_probe.txt`


## 3. Observations (not defects)

- **OBS-1** Login capacity is CPU-bound by bcrypt (cost 12): about 41 logins/s on this 10-core machine. At 100 concurrent users the stress run completes with 0 errors but p95 = 2,035 ms, above the 1,500 ms target - the target holds at the default load (20 users: p95 ~250 ms). Not a defect: it is the price of strong hashing; scale by adding workers.
- **OBS-2** Load tests ran with the load generator and the application on the same laptop (single uvicorn worker, SQLite). Numbers show relative behaviour and correct failure modes, not production capacity.
- **OBS-3** Under an extreme burst (1,000 simultaneous logins) about 43 % of requests receive a clean 503 'Server is busy' - intended back-pressure after the DEF-001 fix.


## 4. Problems found in the test automation itself (all fixed)

| ID | Issue | What happened / fix |
|---|---|---|
| T-1 | TC-02 KPI check could pass on a placeholder | Before the balance loads, the KPI cards and the top bar both show the placeholder '-'; an equality check between them would pass instantly. Fixed: wait for a real rupee amount AND equality. Also fixed a Cypress dashboard screenshot taken mid count-up animation (Rs 428.51). |
| T-2 | JMeter think-time understated the load ~8x | JMeter timers apply to every sampler in their scope, not positionally. Eight timers meant every request waited the sum (~0.8 s): the first LT-03 run showed 58 req/s instead of ~300. Fixed: one timer per thread group. |
| T-3 | JMeter counted expected 4xx answers as failures | Deliberate negative checks (wrong password -> 401, unknown symbol -> 404) showed a false 50 % error rate. Fixed: those assertions use 'Ignore Status'. |
| T-4 | Java HttpClient broke uvicorn | The JDK client attempts an HTTP/2 cleartext upgrade on POST; uvicorn answered 'Invalid HTTP request'. Fixed: force HTTP/1.1. |
| T-5 | Surefire 3.6 dropped testng.xml support | Pinned maven-surefire-plugin 3.5.6 so the TestNG suite file keeps working. |
| T-6 | Cypress screenshots were clipped at 1280 px | Headless Chrome's default window is smaller than the app viewport; fixed with --window-size=2000,1200. |
| T-7 | Chrome 'password found in a data breach' dialog swallowed all input | Signing in with a well-known demo password makes Chrome show a modal that ignores all further clicks. Fixed: password manager + leak detection disabled in every browser launch (Selenium Python/Java, Cypress). |
