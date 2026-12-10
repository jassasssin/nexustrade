# NexusTrade — Selenium UI test suite

Automated browser tests (pytest + Selenium WebDriver + headless Chrome) for the six test cases on the exam sheet,
plus extra coverage. Everything is started by `pytest` itself.

```bash
pip install -r ../requirements.txt -r requirements.txt
pytest                      # from this folder  (or:  pytest tests_selenium  from the project root)
HEADED=1 pytest -k tc03     # watch one test case in a visible browser
```

First run builds the web UI automatically if `frontend/dist` is missing (needs Node/npm). Chrome must be installed;
Selenium Manager downloads the matching driver.

## What happens during a run

1. `conftest.py` starts the real backend on a free port with a **brand-new SQLite database** (deterministic seed data:
   2 demo users, 14 employees). The backend serves the built UI, so the browser sees one origin.
2. Each test gets its **own fresh Chrome** (isolated localStorage / session).
3. Tests that are *not about* the login form skip it: they get a pre-authenticated session through the REST API
   (`admin_session`, `trader_session`). The login and sign-up forms themselves are exercised only by TC-01, TC-02, TC-06 and `test_extra_registration.py`.
4. Employee tests create their **own uniquely named data** (via API) and clean it up afterwards, so tests are
   independent and can run in any order. Results are cross-checked against the database through the REST API.
5. `reports/selenium_report.html` (+ `results.json`) is written at the end; failures also save
   `reports/screenshots/FAIL_*.jpg`.

## Design rules

- **Page Object Model** (`pages/`): locators and actions in page objects, assertions in tests.
- **Stable locators**: only `data-testid` attributes the UI exposes — never CSS classes, XPath-by-position or text.
- **Explicit waits only** (`WebDriverWait`); no `time.sleep`, implicit wait is 0.
- **Traceability**: each file carries `@pytest.mark.tc("TC-0x", "<title from the sheet>", expected=...)`.

| File | Test case |
|---|---|
| `test_tc01_invalid_login.py` | TC-01 Reject login with invalid credentials |
| `test_tc02_dashboard.py` | TC-02 Sign in and open dashboard |
| `test_tc03_add_employee.py` | TC-03 Add a new employee |
| `test_tc04_search_employee.py` | TC-04 Search employee by name |
| `test_tc05_update_employee.py` | TC-05 Update employee details |
| `test_tc06_login_validation.py` | TC-06 Check login form validation |
| `test_extra_registration.py` | extra: sign-up (happy path + sign-in again, duplicates, 8 validation cases, strength meter, tabs/route) |
| `test_extra_*.py` (others) | extra: role access, logout/session/tampered token, employee duplicates, delete, desk filter, trading |

## Options

| Variable | Effect |
|---|---|
| `NEXUSTRADE_URL=http://host:port` | test an already running instance instead of starting one |
| `NEXUSTRADE_PYTHON=/path/to/python` | interpreter used to start the backend |
| `HEADED=1` | show the browser |

Sign-up tests create accounts, which cannot be deleted; against the default fresh test database that is irrelevant, but
against `NEXUSTRADE_URL` they leave `*@example.com` users behind.

## Gotcha worth knowing

Chrome shows a *"password found in a data breach"* dialog after a successful login with well-known passwords such as
`Trader@123`. That dialog swallows **all** later mouse and keyboard input to the page, so every subsequent click is a
silent no-op (JavaScript clicks still work, which makes it very confusing). The driver factory disables the password
manager and leak detection for exactly this reason — keep those options if you build your own driver.
