# Selenium (Java) — Page Object Model framework

Deliverables **1, 4 and 5**: a POM framework that automates the six exam scenarios with **Selenium 4 + TestNG**, produces an
**ExtentReports** HTML report, and writes **screenshots and logs** for every test.

| Exam TC | Scenario | Class | Tests (incl. data rows) |
|---|---|---|---|
| TC-01 | Reject login with invalid credentials | `TC01InvalidLoginTest` | 4 |
| TC-02 | Sign in and open dashboard | `TC02SignInDashboardTest` | 2 |
| TC-03 | Add a new employee | `TC03AddEmployeeTest` | 1 |
| TC-04 | Search employee by name | `TC04SearchEmployeeTest` | 1 |
| TC-05 | Update employee details | `TC05UpdateEmployeeTest` | 3 |
| TC-06 | Check login form validation | `TC06LoginValidationTest` | 9 |

**20 / 20 passed** on the latest run (~2m 45s, Chrome 158 headless, Java 17, Selenium 4.54, TestNG 7.12).

## Run

```bash
cd selenium-java
mvn test                       # starts the real backend itself (fresh SQLite database, free port) and headless Chrome
mvn test -Dheadless=false      # watch the browser
mvn test -Dbase.url=http://127.0.0.1:8000     # test an app that is already running instead
```

Needs JDK 17+, Maven, Python 3 with the app's `requirements.txt` installed (the suite launches `uvicorn`), and Chrome.
`frontend/dist` is built automatically on first run if missing. Every setting can be given as `-Dkey=value` or as the
upper-case environment variable (`APP_PYTHON`, `CHROME_BINARY`, `CHROMEDRIVER_PATH`, `CI`, …) — see `src/test/resources/config.properties`.

## Where the evidence goes (after a run)

| What | Where |
|---|---|
| **Extent report** (dark Spark theme, one node per test with steps, expected result, requirement tags, end-of-test screenshot) | `target/extent-report/ExtentReport.html` |
| **Screenshots** (one per test, PNG, linked from the report) | `target/extent-report/screenshots/` |
| **Log** (Log4j2, timestamp + level + `[TC-id]` + class + message; every click/type and every test step) | `target/logs/nexustrade-selenium.log` |
| **Machine-readable results** (read by the traceability matrix) | `target/results/selenium-java-results.json` |
| The backend's own output (`-Dbackend.log.level=info` adds every request with its status code) | `target/logs/backend.log` |
| JUnit-style XML (for Jenkins) | `target/surefire-reports/` |

## Running a single test

```bash
./practice.sh TC04          # one exam test case (TC01..TC06, or a full class name), headless
./practice.sh TC04 headed   # add `headed` to watch the browser
```
`practice.sh` writes to `target/practice-*`, so the report and results of the full suite are never overwritten.

## Design

```
src/main/java/com/nexustrade/
  framework/   Config · AppServer (starts the real backend) · DriverFactory · ApiClient (test data only) · TestCase annotation
  pages/       BasePage · LoginPage · DashboardPage · EmployeesPage        <- the Page Objects
  reporting/   ExtentManager · ExtentTestManager · TestListener · ScreenshotUtil · Steps
src/test/java/com/nexustrade/tests/   BaseTest + TC01 … TC06
```

* **POM rules.** Tests never touch locators or `WebDriver` calls; pages expose *intent* (`login.signIn(..)`, `employees.search(..)`).
  Locators are keyed on the app's stable `data-testid` attributes — never on layout or CSS classes. (The only XPath finds a table row by the e-mail shown in it, again through `data-testid` attributes.)
* **Explicit waits only** (`WebDriverWait` / `FluentWait` in `BasePage`); no `Thread.sleep`, no implicit wait.
* **Independent tests.** One fresh Chrome per test; data created through the REST API is deleted again in `@AfterMethod`.
  Tests whose subject is *not* the login form start from a token placed in `localStorage`, so one login bug cannot fail every test.
* **Every assertion checks the outcome at two levels** where possible — what the user sees *and* what the backend stored
  (e.g. TC-03 adds an employee in the UI, then reads it back through the REST API and after a page reload).
* **`@TestCase(id, title, expected, requirements)`** ties each method to the exam sheet and to the traceability matrix.
* **Failure behaviour.** The listener attaches the exception and a screenshot to the Extent node on failure; TestNG reports it to Maven.

## The tests were checked the other way round too

A green suite proves little unless it can go red. Three bugs were planted in a *copy* of the app (the original is untouched):
the login error leaks which field was wrong, the name search ignores its query, and an update silently drops the `desk` field.
Result: **6 of 20 tests failed — TC-01 ×4, TC-04, TC-05 (update)** — each with the exact assertion, e.g.
`the message must be generic - it must not reveal which field was wrong expected [Invalid email or password] but found [Wrong password for this account]`;
the other 14 stayed green.

## Notes

* `maven-surefire-plugin` is pinned to **3.5.6**: 3.6.x no longer reads `testng.xml` suite files.
* The Java `HttpClient` used for test data is forced to HTTP/1.1 (its default HTTP/2 upgrade attempt makes uvicorn answer *Invalid HTTP request*).
* Chrome shows a "password found in a data breach" dialog after signing in with a well-known password and then swallows all input;
  `DriverFactory` disables the password manager and leak detection.
