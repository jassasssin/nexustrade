# Traceability Matrix - NexusTrade

_Generated 10 Dec 2026, 00:03 from the real result files of the last run (`python3 deliverables/tools/build_deliverables.py`)._

## 1. Requirement -> tests -> result -> defects

| Req | Requirement | Priority | Automated tests | Status | Defects |
|---|---|---|---|---|---|
| REQ-AUTH-01 | A registered user can sign in with valid credentials; a session token is issued and stored | High | Selenium Py 2/2<br>Selenium Java 2/2<br>Cypress 1/1<br>Backend 3/3 | Covered - all passing | - |
| REQ-AUTH-02 | Invalid credentials are rejected with one generic message; no session is created | High | Selenium Py 4/4<br>Selenium Java 4/4<br>JMeter 1/2<br>Backend 1/1 | Covered - all passing (stress run: see note) | - |
| REQ-AUTH-03 | The login form validates input in the browser with a precise message per field; invalid input sends no request | Medium | Selenium Py 9/9<br>Selenium Java 9/9 | Covered - all passing | - |
| REQ-AUTH-04 | Self-service sign-up creates a trader account (validated, duplicates refused, role cannot be escalated) | High | Selenium Py 13/13<br>JMeter 2/2<br>Backend 1/1 | Covered - all passing | - |
| REQ-SEC-01 | Role-based access: only administrators can see or use the staff directory and employee API | High | Selenium Py 4/4<br>Backend 1/1 | Covered - all passing | - |
| REQ-SEC-02 | Every API call is authenticated by a signed token only - identity is never taken from the URL | Critical | Backend 1/1 | Covered - all passing | DEF-002 |
| REQ-SEC-03 | Authentication endpoints resist brute force (rate limiting / lock-out) | Medium | - | NOT MET - open defect, no passing test | DEF-006 |
| REQ-DASH-01 | After sign-in the dashboard shows a personalised greeting, KPI cards that match the account balance, and a LIVE engine status | High | Selenium Py 2/2<br>Selenium Java 2/2 | Covered - all passing | - |
| REQ-EMP-01 | An administrator can add an employee; it is saved, listed, counted and survives a reload | High | Selenium Py 1/1<br>Selenium Java 1/1<br>Backend 1/1 | Covered - all passing | - |
| REQ-EMP-02 | The directory can be searched by name (case-insensitive, partial); empty state and count follow | High | Selenium Py 1/1<br>Selenium Java 1/1<br>Backend 1/1 | Covered - all passing | - |
| REQ-EMP-03 | An administrator can update an employee; changes show in the table and the database | High | Selenium Py 3/3<br>Selenium Java 3/3<br>Backend 1/1 | Covered - all passing | - |
| REQ-EMP-04 | Invalid or empty employee data is refused with inline messages; duplicates and edge cases are handled | Medium | Selenium Py 7/7<br>Selenium Java 1/1<br>Backend 1/1 | Covered - all passing | - |
| REQ-TRADE-01 | Market and limit orders are accepted and matched by price-time priority | Critical | Selenium Py 2/2<br>Cypress 1/1<br>JMeter 2/2<br>Backend 3/3 | Covered - all passing | - |
| REQ-TRADE-02 | A fill is reflected consistently in order status, balances, portfolio and trade history | Critical | Selenium Py 2/2<br>Cypress 1/1<br>Backend 2/2 | Covered - all passing | DEF-005 |
| REQ-TRADE-03 | The order book stays valid: never crossed (best bid < best ask) and bounded in size | Critical | JMeter 2/2<br>Backend 1/1 | Covered - all passing | DEF-003, DEF-004 |
| REQ-PERF-01 | Login stays responsive under concurrent users (p95 within target, errors <= 1 %) | High | JMeter 1/2 | Covered - all passing (stress run: see note) | DEF-001 |
| REQ-PERF-02 | Order placement stays responsive and correct under concurrent traders | High | JMeter 2/2<br>Backend 1/1 | Covered - all passing | DEF-001 |
| REQ-PERF-03 | Market-data reads stay fast under many concurrent viewers | Medium | JMeter 2/2 | Covered - all passing | - |
| REQ-REL-01 | The service stays available under a burst: no deadlock, overload is rejected cleanly (503) and recovers | Critical | JMeter 4/4<br>Backend 1/1 | Covered - all passing | DEF-001 |

_Note: the JMeter **stress** run (3-5x the default load) is not a gate. Its LT-01 login scenario had 0 errors but missed the p95 target at 100 concurrent users (2,035 ms vs 1,500 ms) because bcrypt caps this machine at ~41 logins/s - see OBS-1 in the Defect Report. REQ-SEC-03 is NOT MET: DEF-006 is open._


## 2. The six exam test cases and where they are automated

| Exam TC | Scenario | Requirements | Java (TestNG + POM) | Python (pytest + POM) | Cypress | JMeter |
|---|---|---|---|---|---|---|
| TC-01 | Reject login with invalid credentials | REQ-AUTH-02 | `TC01InvalidLoginTest.java` - 4/4 passed | `test_tc01_invalid_login.py` - 4/4 passed | - | LT-01 (invalid-credential sampler, 401 asserted) |
| TC-02 | Sign in and open dashboard | REQ-AUTH-01, REQ-DASH-01 | `TC02SignInDashboardTest.java` - 2/2 passed | `test_tc02_dashboard.py` - 2/2 passed | CYP-01 (sign-in + dashboard steps) | LT-01 (valid-credential sampler) |
| TC-03 | Add a new employee | REQ-EMP-01 | `TC03AddEmployeeTest.java` - 1/1 passed | `test_tc03_add_employee.py` - 1/1 passed | - | - |
| TC-04 | Search employee by name | REQ-EMP-02 | `TC04SearchEmployeeTest.java` - 1/1 passed | `test_tc04_search_employee.py` - 1/1 passed | - | - |
| TC-05 | Update employee details | REQ-EMP-03, REQ-EMP-04 | `TC05UpdateEmployeeTest.java` - 3/3 passed | `test_tc05_update_employee.py` - 3/3 passed | - | - |
| TC-06 | Check login form validation | REQ-AUTH-03 | `TC06LoginValidationTest.java` - 9/9 passed | `test_tc06_login_validation.py` - 9/9 passed | - | - |

## 3. Totals of the last run

- Gating tests executed: **74** - PASS **74**, FAIL **0**
- Selenium (Python/pytest): 43/43 passed
- Selenium (Java/TestNG, POM): 20/20 passed
- Cypress: 1/1 passed
- JMeter (default load): 4/4 passed
- JMeter (stress, 3-5x load): 3/4 passed
- Backend suites (Python): 6/6 passed


## 4. Every executed test

| Tool | ID | Test | Case | Result | Req |
|---|---|---|---|---|---|
| Selenium (Python/pytest) | EXTRA | Role-based access: a trader has no Employees tab and is refused on a direct URL |  | PASS | REQ-SEC-01 |
| Selenium (Python/pytest) | EXTRA | Sign out clears the session and private pages stay protected afterwards |  | PASS | REQ-SEC-01 |
| Selenium (Python/pytest) | EXTRA | The signed-in session persists across a browser reload |  | PASS | REQ-SEC-01 |
| Selenium (Python/pytest) | EXTRA | A forged / expired token is rejected by the server and the user is sent back to login |  | PASS | REQ-SEC-01 |
| Selenium (Python/pytest) | EXTRA | Adding an employee with an e-mail that already exists is rejected by the server |  | PASS | REQ-EMP-04 |
| Selenium (Python/pytest) | EXTRA | The Add form blocks an empty submit and names every missing field |  | PASS | REQ-EMP-04 |
| Selenium (Python/pytest) | EXTRA | Deleting an employee asks for confirmation; 'Keep' aborts, 'Remove' deletes |  | PASS | REQ-EMP-04 |
| Selenium (Python/pytest) | EXTRA | The desk chips filter the directory to a single desk |  | PASS | REQ-EMP-04 |
| Selenium (Python/pytest) | EXTRA | Sign up: a new user creates an account, lands on the dashboard as a trader and can sign in again later |  | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign up with an e-mail that is already registered is refused with a message on the e-mail field | fresh-account | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign up with an e-mail that is already registered is refused with a message on the e-mail field | seeded-admin-in-other-case | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | everything-empty | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | name-too-short | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | digits-in-name | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | malformed-email | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | password-too-short | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | password-without-number | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | password-without-letter | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form validation: invalid input is stopped in the browser with one precise message per field | confirmation-differs | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | Sign-up form: the strength meter and the rule checklist react to every keystroke |  | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | The auth page switches between Sign in and Create account (tabs, links and the #/register URL) |  | PASS | REQ-AUTH-04 |
| Selenium (Python/pytest) | EXTRA | A market BUY is matched by the engine, the order shows as filled and buying power drops |  | PASS | REQ-TRADE-01, REQ-TRADE-02 |
| Selenium (Python/pytest) | EXTRA | Selling shares that are not owned is rejected, not silently accepted |  | PASS | REQ-TRADE-01, REQ-TRADE-02 |
| Selenium (Python/pytest) | TC-01 | Reject login with invalid credentials | valid-email-wrong-password | PASS | REQ-AUTH-02 |
| Selenium (Python/pytest) | TC-01 | Reject login with invalid credentials | unknown-email | PASS | REQ-AUTH-02 |
| Selenium (Python/pytest) | TC-01 | Reject login with invalid credentials | password-differs-only-in-case | PASS | REQ-AUTH-02 |
| Selenium (Python/pytest) | TC-01 | Reject login with invalid credentials | another-users-password | PASS | REQ-AUTH-02 |
| Selenium (Python/pytest) | TC-02 | Sign in and open dashboard | typed-credentials | PASS | REQ-AUTH-01, REQ-DASH-01 |
| Selenium (Python/pytest) | TC-02 | Sign in and open dashboard | demo-account-button | PASS | REQ-AUTH-01, REQ-DASH-01 |
| Selenium (Python/pytest) | TC-03 | Add a new employee |  | PASS | REQ-EMP-01 |
| Selenium (Python/pytest) | TC-04 | Search employee by name |  | PASS | REQ-EMP-02 |
| Selenium (Python/pytest) | TC-05 | Update employee details |  | PASS | REQ-EMP-03, REQ-EMP-04 |
| Selenium (Python/pytest) | TC-05 | Update employee details |  | PASS | REQ-EMP-03, REQ-EMP-04 |
| Selenium (Python/pytest) | TC-05 | Update employee details |  | PASS | REQ-EMP-03, REQ-EMP-04 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | both-fields-empty | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | email-only-whitespace | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | email-without-at-sign | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | email-without-domain-suffix | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | sql-injection-style-email | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | password-too-short | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation | password-empty | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation |  | PASS | REQ-AUTH-03 |
| Selenium (Python/pytest) | TC-06 | Check login form validation |  | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-01 | Reject login with invalid credentials | valid-email-wrong-password | PASS | REQ-AUTH-02 |
| Selenium (Java/TestNG, POM) | TC-01 | Reject login with invalid credentials | unknown-email | PASS | REQ-AUTH-02 |
| Selenium (Java/TestNG, POM) | TC-01 | Reject login with invalid credentials | password-differs-only-in-case | PASS | REQ-AUTH-02 |
| Selenium (Java/TestNG, POM) | TC-01 | Reject login with invalid credentials | another-users-password | PASS | REQ-AUTH-02 |
| Selenium (Java/TestNG, POM) | TC-02 | Sign in and open dashboard | typed-credentials | PASS | REQ-AUTH-01, REQ-DASH-01 |
| Selenium (Java/TestNG, POM) | TC-02 | Sign in and open dashboard | demo-account-button | PASS | REQ-AUTH-01, REQ-DASH-01 |
| Selenium (Java/TestNG, POM) | TC-03 | Add a new employee |  | PASS | REQ-EMP-01 |
| Selenium (Java/TestNG, POM) | TC-04 | Search employee by name |  | PASS | REQ-EMP-02 |
| Selenium (Java/TestNG, POM) | TC-05 | Update employee details |  | PASS | REQ-EMP-03 |
| Selenium (Java/TestNG, POM) | TC-05 | Update employee details - saving without changes |  | PASS | REQ-EMP-03 |
| Selenium (Java/TestNG, POM) | TC-05 | Update employee details - blocked when the name is cleared |  | PASS | REQ-EMP-03, REQ-EMP-04 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation - errors clear when corrected |  | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | both-fields-empty | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | email-only-whitespace | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | email-without-at-sign | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | email-without-domain-suffix | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | sql-injection-style-email | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | password-too-short | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation | password-empty | PASS | REQ-AUTH-03 |
| Selenium (Java/TestNG, POM) | TC-06 | Check login form validation - password visibility toggle |  | PASS | REQ-AUTH-03 |
| Cypress | CYP-01 | CYP-01 Trader journey: sign in -> place market order -> order is filled fills a market BUY against the live book and shows it everywhere |  | PASS | REQ-AUTH-01, REQ-TRADE-01, REQ-TRADE-02 |
| JMeter (default load) | LT-01 | login load | 400 requests, 0.0 % errors, p95 242 ms, 26.2 req/s | PASS | REQ-PERF-01, REQ-AUTH-02 |
| JMeter (default load) | LT-02 | order placement load | 1220 requests, 0.0 % errors, p95 16 ms, 73.8 req/s | PASS | REQ-PERF-02, REQ-AUTH-04, REQ-TRADE-01, REQ-REL-01 |
| JMeter (default load) | LT-03 | market data read load | 8000 requests, 0.0 % errors, p95 5 ms, 299.5 req/s | PASS | REQ-PERF-03 |
| JMeter (stress, 3-5x load) | LT-01 | login load | 1000 requests, 0.0 % errors, p95 2035 ms, 41.1 req/s | FAIL | REQ-PERF-01, REQ-AUTH-02 |
| JMeter (stress, 3-5x load) | LT-02 | order placement load | 6100 requests, 0.0 % errors, p95 142 ms, 338.8 req/s | PASS | REQ-PERF-02, REQ-AUTH-04, REQ-TRADE-01, REQ-REL-01 |
| JMeter (stress, 3-5x load) | LT-03 | market data read load | 48000 requests, 0.0 % errors, p95 5 ms, 1762.6 req/s | PASS | REQ-PERF-03 |
| JMeter (default load) | LT-integrity | post-load integrity: order books uncrossed, engine healthy | after the default load run (5 symbols) | PASS | REQ-TRADE-03, REQ-REL-01 |
| JMeter (stress, 3-5x load) | LT-integrity | post-load integrity: order books uncrossed, engine healthy | after the stress run (5 symbols) | PASS | REQ-TRADE-03, REQ-REL-01 |
| Backend suites (Python) | test_matching_engine | Price-time priority, partial fills, cancel, market orders |  | PASS | REQ-TRADE-01, REQ-TRADE-03 |
| Backend suites (Python) | test_consistency | 40 concurrent threads - shares/cash conserved, no overfill, cash == trade value |  | PASS | REQ-TRADE-02, REQ-REL-01 |
| Backend suites (Python) | test_throughput | Matching-engine throughput (orders/second) |  | PASS | REQ-PERF-02 |
| Backend suites (Python) | test_api | Every REST endpoint end to end | 24 checks | PASS | REQ-TRADE-01, REQ-TRADE-02, REQ-AUTH-01 |
| Backend suites (Python) | test_integration | The exact call sequence the web UI makes (contract) | 14 checks | PASS | REQ-AUTH-01, REQ-TRADE-01 |
| Backend suites (Python) | test_auth_employees | Login errors, JWT, RBAC, employee CRUD/search, sign-up validation + race | 69 checks | PASS | REQ-AUTH-01, REQ-AUTH-02, REQ-AUTH-04, REQ-SEC-01, REQ-SEC-02, REQ-EMP-01, REQ-EMP-02, REQ-EMP-03, REQ-EMP-04 |

_Evidence per tool: Java -> `selenium-java/target/extent-report/ExtentReport.html`; Python -> `tests_selenium/reports/selenium_report.html`; Cypress -> `cypress/reports/html/index.html`; JMeter -> `jmeter/results/*-dashboard/index.html`._
