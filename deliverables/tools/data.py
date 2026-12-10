"""Static, human-written content for the Traceability Matrix and the Defect Report.
Everything *measured* (pass/fail, counts, timings) is read from the real result files by build_deliverables.py -
only requirement wording, defect narratives and the test-to-requirement mapping live here."""

ENVIRONMENT = ("macOS (Apple silicon, 10 cores) | Python 3.12 + FastAPI + SQLAlchemy (SQLite, WAL), uvicorn 1 worker | "
               "Chrome 158 headless | Selenium 4.54 (Python + Java 17 / TestNG 7.12) | Cypress 16.5.1 | JMeter 5.6.3")

# The six scenarios of the exam test-case sheet (numbering = order in the sheet)
EXAM_TESTS = [
    ("TC-01", "Reject login with invalid credentials", "REQ-AUTH-02"),
    ("TC-02", "Sign in and open dashboard", "REQ-AUTH-01, REQ-DASH-01"),
    ("TC-03", "Add a new employee", "REQ-EMP-01"),
    ("TC-04", "Search employee by name", "REQ-EMP-02"),
    ("TC-05", "Update employee details", "REQ-EMP-03, REQ-EMP-04"),
    ("TC-06", "Check login form validation", "REQ-AUTH-03"),
]

# id, title, priority, source
REQUIREMENTS = [
    ("REQ-AUTH-01", "A registered user can sign in with valid credentials; a session token is issued and stored", "High", "Exam TC-02"),
    ("REQ-AUTH-02", "Invalid credentials are rejected with one generic message; no session is created", "High", "Exam TC-01"),
    ("REQ-AUTH-03", "The login form validates input in the browser with a precise message per field; invalid input sends no request", "Medium", "Exam TC-06"),
    ("REQ-AUTH-04", "Self-service sign-up creates a trader account (validated, duplicates refused, role cannot be escalated)", "High", "Added in v2"),
    ("REQ-SEC-01", "Role-based access: only administrators can see or use the staff directory and employee API", "High", "Added in v2"),
    ("REQ-SEC-02", "Every API call is authenticated by a signed token only - identity is never taken from the URL", "Critical", "Defect DEF-002"),
    ("REQ-SEC-03", "Authentication endpoints resist brute force (rate limiting / lock-out)", "Medium", "Found by exploratory security probe"),
    ("REQ-DASH-01", "After sign-in the dashboard shows a personalised greeting, KPI cards that match the account balance, and a LIVE engine status", "High", "Exam TC-02"),
    ("REQ-EMP-01", "An administrator can add an employee; it is saved, listed, counted and survives a reload", "High", "Exam TC-03"),
    ("REQ-EMP-02", "The directory can be searched by name (case-insensitive, partial); empty state and count follow", "High", "Exam TC-04"),
    ("REQ-EMP-03", "An administrator can update an employee; changes show in the table and the database", "High", "Exam TC-05"),
    ("REQ-EMP-04", "Invalid or empty employee data is refused with inline messages; duplicates and edge cases are handled", "Medium", "Exam TC-05 (negative paths)"),
    ("REQ-TRADE-01", "Market and limit orders are accepted and matched by price-time priority", "Critical", "Core product"),
    ("REQ-TRADE-02", "A fill is reflected consistently in order status, balances, portfolio and trade history", "Critical", "Core product / DEF-005"),
    ("REQ-TRADE-03", "The order book stays valid: never crossed (best bid < best ask) and bounded in size", "Critical", "DEF-003, DEF-004"),
    ("REQ-PERF-01", "Login stays responsive under concurrent users (p95 within target, errors <= 1 %)", "High", "JMeter LT-01"),
    ("REQ-PERF-02", "Order placement stays responsive and correct under concurrent traders", "High", "JMeter LT-02"),
    ("REQ-PERF-03", "Market-data reads stay fast under many concurrent viewers", "Medium", "JMeter LT-03"),
    ("REQ-REL-01", "The service stays available under a burst: no deadlock, overload is rejected cleanly (503) and recovers", "Critical", "Defect DEF-001"),
]

# Python/pytest suite: test file -> requirements
PYTHON_FILE_REQS = {
    "test_tc01_invalid_login.py": ["REQ-AUTH-02"],
    "test_tc02_dashboard.py": ["REQ-AUTH-01", "REQ-DASH-01"],
    "test_tc03_add_employee.py": ["REQ-EMP-01"],
    "test_tc04_search_employee.py": ["REQ-EMP-02"],
    "test_tc05_update_employee.py": ["REQ-EMP-03", "REQ-EMP-04"],
    "test_tc06_login_validation.py": ["REQ-AUTH-03"],
    "test_extra_access_control.py": ["REQ-SEC-01"],
    "test_extra_employee_edge_cases.py": ["REQ-EMP-04"],
    "test_extra_trading_flow.py": ["REQ-TRADE-01", "REQ-TRADE-02"],
    "test_extra_registration.py": ["REQ-AUTH-04"],
}

CYPRESS_REQS = {"CYP-01": ["REQ-AUTH-01", "REQ-TRADE-01", "REQ-TRADE-02"]}

JMETER_REQS = {
    "LT-01_login_load": ["REQ-PERF-01", "REQ-AUTH-02"],
    "LT-02_order_placement_load": ["REQ-PERF-02", "REQ-AUTH-04", "REQ-TRADE-01", "REQ-REL-01"],
    "LT-03_market_data_read_load": ["REQ-PERF-03"],
}

# requirement -> defects that concern it
DEFECT_REQS = {"REQ-REL-01": ["DEF-001"], "REQ-PERF-01": ["DEF-001"], "REQ-PERF-02": ["DEF-001"], "REQ-SEC-02": ["DEF-002"],
               "REQ-TRADE-03": ["DEF-003", "DEF-004"], "REQ-TRADE-02": ["DEF-005"], "REQ-SEC-03": ["DEF-006"]}

# Where each defect's proof lives (relative to deliverables/)
E1 = "evidence/DEF-001-connection-pool-deadlock/"
E2 = "evidence/v1-defects/"

DEFECTS = [
    dict(
        id="DEF-001", severity="Critical", priority="P1", status="Fixed - Verified", module="Backend / persistence (app/models.py: engine + get_db)",
        found_in="v2 (current build)", found_by="JMeter stress run (LT-01, LT-02 at 100 users); reproduced with burst script; root-caused with thread dump",
        title="Database connection-pool deadlock: a burst of ~40+ simultaneous requests makes login/order APIs fail with HTTP 500 or hang for 30-60 s",
        steps=("1. Start the backend on a fresh database (default bcrypt cost).\n"
               "2. Send 100 simultaneous POST /api/v1/auth/login with valid credentials "
               "(python3 deliverables/tools/burst_login.py <app root> 100  -  or run the JMeter stress configuration, 100 users).\n"
               "3. Watch the responses and the server log."),
        expected="All 100 requests succeed (slower under load) - or the excess is rejected quickly with 503 - and the service recovers immediately.",
        actual=("Burst of 100 (saved run): 38 requests returned HTTP 500 with 'sqlalchemy.exc.TimeoutError: QueuePool limit of size 5 overflow 10 reached', "
                "the others took ~31 s. (Earlier live run: 5 OK / 39 x HTTP 500 / 56 hung >60 s.)\n"
                "JMeter stress BEFORE the fix: LT-01 68 % errors (avg 13.8 s); LT-02 100 % errors (6,100 of 6,100 requests timed out at 20 s). "
                "The server process stayed up and the read-only market-data scenario LT-03 then completed with 0 errors - the failure was confined to the database-backed endpoints."),
        root_cause=("Thread dump 3 s into the burst: all 40 worker threads blocked in pool.checkout (authenticate <- login) while the pool sat pinned at 15/15 "
                    "connections for 45+ s. FastAPI runs sync endpoints, the serialisation of their response and the clean-up of 'yield' dependencies (get_db) in one 40-thread pool. "
                    "A request keeps its connection until that clean-up runs; the clean-up queues behind handlers that are themselves waiting for a connection -> "
                    "circular wait until pool_timeout. Two tempting fixes were tried and MEASURED: a bigger pool only moved the cliff (100 simultaneous OK, 200 still failed 78), "
                    "and making get_db async without admission control was worse (deadlock already at 100)."),
        fix=("app/models.py: pool headroom (20 + 40) plus admission control - get_db() is async and takes a per-event-loop semaphore (DB_SLOTS = 50, below the pool capacity of 60). "
             "Waiting requests wait on the event loop holding neither a thread nor a connection, so admitted work can always finish; after 10 s of waiting the client gets 503 + Retry-After. "
             "All sizes are environment variables (NEXUS_DB_POOL_SIZE / _MAX_OVERFLOW / _SLOTS / _WAIT_SECONDS)."),
        retest=("Burst 100 / 200 / 400: all HTTP 200 in 2.1 / 4.2 / 8.4 s. Burst 1000: 566 x 200 + 434 x clean 503, zero QueuePool errors, peak connections <= 49 of 60. "
                "JMeter stress AFTER the fix: LT-01 0 errors, LT-02 0 errors (6,100 requests, 339 req/s), LT-03 0 errors. "
                "Default load: login avg 209-217 ms vs 205-208 ms before (no measurable overhead). Post-load integrity check: books uncrossed. "
                "Regression after the fix: backend suites 6/6, Python Selenium 43/43, Java Selenium 20/20, Cypress 1/1."),
        residual="Beyond ~500 simultaneous new requests some are answered 503 by design (documented). Login throughput itself is capped by bcrypt (see observation OBS-1).",
        evidence=[E1 + "before_fix_burst.txt", E1 + "root_cause_before_fix.txt", E1 + "after_fix_burst.txt",
                  E1 + "jmeter_stress_BEFORE_fix_SUMMARY.md", E1 + "jmeter_stress_AFTER_fix_SUMMARY.md"],
        tests="JMeter LT-01, LT-02 (stress configuration); deliverables/tools/burst_login.py"),
    dict(
        id="DEF-002", severity="Critical", priority="P1", status="Fixed - Verified", module="Backend / authentication",
        found_in="v1 (original project)", found_by="Exploratory API testing of the original code (project-selection review)",
        title="Authentication bypass: identity is taken from the ?x_user_email= query parameter - no password, no token; unknown e-mails auto-create funded accounts",
        steps=("1. Start the ORIGINAL v1 code.\n2. POST /api/v1/orders?x_user_email=alice@example.com (no credentials) - order is created as alice.\n"
               "3. GET /api/v1/orders?x_user_email=alice@example.com - alice's orders are returned to anyone.\n"
               "4. GET /api/v1/users/me/balance?x_user_email=mallory@example.com for an e-mail that never registered."),
        expected="401 Unauthorized for every request without valid credentials; no account is created implicitly.",
        actual=("Order created (201) and alice's orders readable (200) with only a URL parameter; the documented X-User-Email header was ignored; "
                "the invented e-mail got a brand-new account with a free Rs 10,00,000 balance."),
        root_cause="v1 identified callers by a client-supplied query parameter and created users on first sight; there was no credential check at all.",
        fix="v2: bcrypt password hashes, signed JWT bearer tokens, role-based access (admin / trader), explicit sign-up; the query parameter is ignored.",
        retest=("Same four calls on v2: HTTP 401 x 4, login as an invented e-mail 401, real token 200 (retest_output.txt). "
                "test_auth_employees.py: 69 checks pass (incl. role escalation and token tampering). Selenium TC-01 / TC-06 and Python sign-up tests pass."),
        residual="-", evidence=[E2 + "v1_probe1_auth_and_book.txt", "evidence/v2-retest/retest_output.txt"],
        tests="test_auth_employees.py; Selenium TC-01, TC-06; extra registration tests"),
    dict(
        id="DEF-003", severity="High", priority="P1", status="Fixed - Verified", module="Market simulator / order book",
        found_in="v1 (original project)", found_by="Exploratory testing - sampling the live order book",
        title="Order book becomes crossed (best bid above best ask) within seconds of start-up",
        steps="1. Start the ORIGINAL v1 code.\n2. GET /api/v1/market/orderbook/AAPL at t = 0, 10, 20, 30 s and compare best bid with best ask.",
        expected="best bid < best ask at all times (a crossed book means trades should already have happened).",
        actual="t=0 s 185.31 / 185.66 (valid); t=10 s best bid 185.31 > best ask 184.66 (CROSSED) and it stayed crossed at 20 s and 30 s.",
        root_cause="v1 seed_book() inserted the market maker's quotes straight into the book (book.bids.add / book.asks.add) - bypassing the matching step - around a drifting reference price while the older quotes stayed, so a fresh bid could sit above an older ask.",
        fix="v2 engine.requote(): under the engine lock it removes the maker's previous quotes and submits the new ones THROUGH match(), so a quote that would cross a resting order trades with it instead of sitting on top of it.",
        retest="Same 30 s sampling on v2: never crossed (spread ~0.08). JMeter post-load integrity check: all five symbols uncrossed after both load runs (9,620 and 55,100 requests).",
        residual="-", evidence=[E2 + "v1_probe1_auth_and_book.txt", "evidence/v2-retest/retest_output.txt"],
        tests="test_matching_engine.py; JMeter post-load integrity check"),
    dict(
        id="DEF-004", severity="High", priority="P2", status="Fixed - Verified", module="Market simulator / order book",
        found_in="v1 (original project)", found_by="Exploratory testing - in-process soak of the market maker",
        title="Order book grows without bound (memory leak / self-inflicted denial of service)",
        steps="1. Import the ORIGINAL v1 market maker, seed the books.\n2. Run its once-per-second re-seed 60, 600 and 3,600 times (1 min, 10 min, 1 h of production time).\n3. Count resting orders on AAPL.",
        expected="A bounded book (one quote ladder, ~16 resting orders).",
        actual="16 -> 376 (1 min) -> 3,616 (10 min) -> 21,616 resting orders (1 h); price levels 16 -> 3,339.",
        root_cause="v1 reseed_all() ('top up depth without full reset') adds 3 levels x 2 sides = 6 orders per symbol every second and never removes the old ones: 16 + 6 x 60 = 376 after one minute, exactly as measured.",
        fix="v2 tick_all() replaces the maker's whole ladder every tick via engine.requote() (old quotes removed, new ones matched/placed), so the book stays at one ladder.",
        retest="Same soak on v2: 16 resting orders / 16 levels at start, after 1 min, 10 min and 60 min.",
        residual="-", evidence=[E2 + "v1_probe2_book_growth.txt", "evidence/v2-retest/retest_output.txt"], tests="test_consistency.py; retest script"),
    dict(
        id="DEF-005", severity="High", priority="P2", status="Fixed - Verified", module="Order execution",
        found_in="v1 (original project)", found_by="Exploratory testing - two-trader scenario",
        title="A resting order that has been completely filled still shows status OPEN",
        steps=("1. Alice rests a LIMIT BUY of 5 just below the best ask.\n2. Bob market-buys 5, then market-sells 5 (his sell hits Alice's bid).\n3. GET Alice's order."),
        expected="Alice's order reads FILLED with filled_qty 5/5.",
        actual="Bob's sell reports FILLED, but Alice's order afterwards: status=OPEN filled_qty=5/5 (inconsistent; UI would offer to cancel a completed order).",
        root_cause="v1 _settle_fill() raised filled_qty on BOTH orders, but place_order() only recomputed the status (OPEN / PARTIAL / FILLED) of the incoming order, so the resting counter-party kept status OPEN while its filled_qty reached 5/5.",
        fix="v2 _settle_fill() sets status FILLED / PARTIAL on both orders of every trade (execution.py), next to the optimistic-lock version bump.",
        retest="Same scenario on v2: Alice's order = FILLED 5/5. test_consistency.py (40-thread load) confirms shares/cash conserved and no overfill.",
        residual="-", evidence=[E2 + "v1_probe3_order_status.txt", "evidence/v2-retest/retest_output.txt"],
        tests="test_matching_engine.py; test_consistency.py; Cypress CYP-01"),
    dict(
        id="DEF-006", severity="Medium", priority="P3", status="Open - known limitation", module="Backend / authentication",
        found_in="v2 (current build)", found_by="Exploratory security probe",
        title="No rate limiting or lock-out on login and sign-up: unlimited password guesses and unlimited account creation",
        steps="1. POST /api/v1/auth/login 60 times in a row with wrong passwords for admin@nexustrade.com.\n2. Log in with the correct password.\n3. POST /api/v1/auth/register 30 times in a row.",
        expected="After a small number of failures the account / client is throttled (HTTP 429 + Retry-After) or temporarily locked; bulk sign-ups are throttled.",
        actual="All 60 wrong attempts answered 401 within 0.1 s, the correct password still worked (no lock-out), and 30 sign-ups in 0.0 s all returned 201.",
        root_cause="No attempt counter or limiter exists; bcrypt cost is the only (weak) brake.",
        fix="Not implemented. Recommended: sliding-window limiter keyed by (e-mail, client IP) - e.g. 5 failures / 15 min -> 429 - plus a per-IP sign-up limit; configurable and switched off for the automated suites.",
        retest="n/a - open. Accepted for the exam scope; a naive lock-out would break the negative-login tests (TC-01, LT-01), so the thresholds need a deliberate decision.",
        residual="A known, documented gap - disclose it, do not hide it.",
        evidence=["evidence/open-issues/DEF-006_login_bruteforce_probe.txt"], tests="none yet (REQ-SEC-03 uncovered by design until fixed)"),
]

OBSERVATIONS = [
    ("OBS-1", "Login capacity is CPU-bound by bcrypt (cost 12): about 41 logins/s on this 10-core machine. At 100 concurrent users the stress run completes with 0 errors but p95 = 2,035 ms, "
              "above the 1,500 ms target - the target holds at the default load (20 users: p95 ~250 ms). Not a defect: it is the price of strong hashing; scale by adding workers."),
    ("OBS-2", "Load tests ran with the load generator and the application on the same laptop (single uvicorn worker, SQLite). Numbers show relative behaviour and correct failure modes, not production capacity."),
    ("OBS-3", "Under an extreme burst (1,000 simultaneous logins) about 43 % of requests receive a clean 503 'Server is busy' - intended back-pressure after the DEF-001 fix."),
]

TEST_SUITE_ISSUES = [
    ("T-1", "TC-02 KPI check could pass on a placeholder", "Before the balance loads, the KPI cards and the top bar both show the placeholder '-'; an equality check between them would pass instantly. Fixed: wait for a real rupee amount AND equality. Also fixed a Cypress dashboard screenshot taken mid count-up animation (Rs 428.51)."),
    ("T-2", "JMeter think-time understated the load ~8x", "JMeter timers apply to every sampler in their scope, not positionally. Eight timers meant every request waited the sum (~0.8 s): the first LT-03 run showed 58 req/s instead of ~300. Fixed: one timer per thread group."),
    ("T-3", "JMeter counted expected 4xx answers as failures", "Deliberate negative checks (wrong password -> 401, unknown symbol -> 404) showed a false 50 % error rate. Fixed: those assertions use 'Ignore Status'."),
    ("T-4", "Java HttpClient broke uvicorn", "The JDK client attempts an HTTP/2 cleartext upgrade on POST; uvicorn answered 'Invalid HTTP request'. Fixed: force HTTP/1.1."),
    ("T-5", "Surefire 3.6 dropped testng.xml support", "Pinned maven-surefire-plugin 3.5.6 so the TestNG suite file keeps working."),
    ("T-6", "Cypress screenshots were clipped at 1280 px", "Headless Chrome's default window is smaller than the app viewport; fixed with --window-size=2000,1200."),
    ("T-7", "Chrome 'password found in a data breach' dialog swallowed all input", "Signing in with a well-known demo password makes Chrome show a modal that ignores all further clicks. Fixed: password manager + leak detection disabled in every browser launch (Selenium Python/Java, Cypress)."),
]
