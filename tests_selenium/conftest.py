"""
Selenium test harness for NexusTrade.

What `pytest` does for you, with zero manual setup
  1. starts the real backend (FastAPI + matching engine) on a free port with a brand-new SQLite database;
     the backend also serves the built React UI, so the browser talks to ONE origin;
  2. launches a fresh headless Chrome for every test (isolated localStorage / session);
  3. records every step, takes a final screenshot (and saves a PNG on failure);
  4. writes reports/selenium_report.html - a test-case -> result traceability report - plus junit.xml.

Environment variables
  NEXUSTRADE_URL      test an already running instance instead of starting one
  NEXUSTRADE_PYTHON   python used to start the backend (default: the interpreter running pytest)
  HEADED=1            show the browser window
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
import selenium
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

sys.path.insert(0, str(Path(__file__).parent))
from pages import DashboardPage, EmployeesPage, LoginPage, OrdersPage, RegisterPage, TradePage   # noqa: E402
from report_html import build_report                                                # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPORTS = HERE / "reports"
SHOTS = REPORTS / "screenshots"

ADMIN = {"email": "admin@nexustrade.com", "password": "Admin@123", "name": "Alex Morgan"}
TRADER = {"email": "trader@nexustrade.com", "password": "Trader@123", "name": "Priya Shah"}

_RESULTS: List[Dict[str, Any]] = []
_ENV: Dict[str, str] = {}


# ───────────────────────────── the system under test ─────────────────────────────
def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_http(url: str, timeout: float = 60.0) -> None:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except Exception as e:      # noqa: BLE001 - server still booting
            last = e
        time.sleep(0.4)
    raise RuntimeError(f"backend did not become ready at {url}: {last}")


def _ensure_ui_built() -> None:
    if (ROOT / "frontend" / "dist" / "index.html").exists():
        return
    npm = shutil.which("npm")
    if not npm:
        pytest.exit("frontend/dist is missing and npm is not installed. Run: cd frontend && npm install && npm run build", 2)
    print("\n[setup] building the web UI (first run only)...")
    subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=ROOT / "frontend", check=True)
    subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", check=True)


@pytest.fixture(scope="session")
def base_url():
    external = os.environ.get("NEXUSTRADE_URL")
    if external:
        _ENV["target"] = f"{external} (external instance)"
        yield external.rstrip("/")
        return

    _ensure_ui_built()
    tmp = Path(tempfile.mkdtemp(prefix="nexustrade-selenium-"))
    port = _free_port()
    env = {**os.environ,
           "DATABASE_URL": f"sqlite:///{tmp / 'test.db'}",     # brand-new database => deterministic seed data
           "NEXUS_BCRYPT_ROUNDS": "4",                          # faster password hashing for tests only
           "NEXUS_JWT_SECRET": "selenium-test-secret-0123456789abcdef"}
    log = open(tmp / "backend.log", "w")
    proc = subprocess.Popen(
        [os.environ.get("NEXUSTRADE_PYTHON", sys.executable), "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    try:
        _wait_http(f"{url}/api/v1/market/symbols")
    except Exception:
        proc.terminate()
        log.close()
        raise RuntimeError(f"backend failed to start:\n{(tmp / 'backend.log').read_text()[-2000:]}")
    _ENV["target"] = f"{url} (fresh database, started by the test run)"
    yield url
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()
    shutil.rmtree(tmp, ignore_errors=True)


# ───────────────────────────── REST helper (set-up / verification only) ─────────────────────────────
class NexusAPI:
    """Tiny REST client used for *preconditions* and *independent verification* - never to drive the UI under test."""

    def __init__(self, base: str):
        self.base = base
        self._tokens: Dict[str, str] = {}

    def _call(self, method: str, path: str, body: Optional[dict] = None, token: Optional[str] = None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json",
                                              **({"Authorization": f"Bearer {token}"} if token else {})})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
                return r.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raw = e.read()
            return e.code, json.loads(raw) if raw else None

    def login(self, account: Dict[str, str]) -> Dict[str, Any]:
        status, data = self._call("POST", "/api/v1/auth/login", {"email": account["email"], "password": account["password"]})
        assert status == 200, f"API login failed: {status} {data}"
        self._tokens[account["email"]] = data["access_token"]
        return data

    def register(self, name: str, email: str, password: str) -> int:
        """Create a trader account through the API (used as a precondition); returns the HTTP status."""
        status, _ = self._call("POST", "/api/v1/auth/register", {"name": name, "email": email, "password": password})
        return status

    def admin_token(self) -> str:
        return self._tokens.get(ADMIN["email"]) or self.login(ADMIN)["access_token"]

    def create_employee(self, **kw) -> Dict[str, Any]:
        status, data = self._call("POST", "/api/v1/employees", kw, self.admin_token())
        assert status in (200, 201), f"create_employee failed: {status} {data}"
        return data

    def list_employees(self, q: str = "") -> List[Dict[str, Any]]:
        status, data = self._call("GET", f"/api/v1/employees?search={urllib.request.quote(q)}", token=self.admin_token())
        assert status == 200, f"list_employees failed: {status} {data}"
        return data

    def find_employee(self, email: str) -> Optional[Dict[str, Any]]:
        return next((e for e in self.list_employees() if e["email"].lower() == email.lower()), None)

    def delete_employee(self, emp_id: str) -> None:
        self._call("DELETE", f"/api/v1/employees/{emp_id}", token=self.admin_token())


@pytest.fixture(scope="session")
def api(base_url) -> NexusAPI:
    return NexusAPI(base_url)


@pytest.fixture
def employees_to_cleanup(api):
    """Collect e-mails of employees a test creates; they are removed afterwards so tests stay independent."""
    emails: List[str] = []
    yield emails
    for e in emails:
        found = api.find_employee(e)
        if found:
            api.delete_employee(found["id"])


@pytest.fixture
def employee_factory(api, employees_to_cleanup):
    def make(name: str, **kw) -> Dict[str, Any]:
        token = uuid.uuid4().hex[:6]
        local = name.lower().replace(" ", ".")
        payload = {"name": name, "email": f"{local}.{token}@nexustrade.com", "position": "Trader",
                   "desk": "Equities", "status": "Active", "phone": None, **kw}
        emp = api.create_employee(**payload)
        employees_to_cleanup.append(emp["email"])
        return emp
    return make


# ───────────────────────────── browser ─────────────────────────────
def _make_driver() -> webdriver.Chrome:
    o = Options()
    if not os.environ.get("HEADED"):
        o.add_argument("--headless=new")
        o.add_argument("--hide-scrollbars")
    o.add_argument("--window-size=1440,900")
    for flag in ("--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"):
        o.add_argument(flag)            # software WebGL so the 3D scenes render on any machine / CI box
    # Chrome pops up a "password found in a data breach" dialog after a successful login with a well-known demo
    # password (e.g. Trader@123). That dialog silently swallows ALL further mouse/keyboard input to the page and
    # makes every later click a no-op - so the password manager and leak detection are switched off.
    o.add_argument("--disable-features=PasswordLeakDetection,SafetyCheck")
    o.add_experimental_option("prefs", {"credentials_enable_service": False,
                                        "profile.password_manager_enabled": False,
                                        "profile.password_manager_leak_detection": False})
    o.add_experimental_option("excludeSwitches", ["enable-automation"])
    o.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    d = webdriver.Chrome(options=o)
    d.implicitly_wait(0)                # explicit waits only - never mix the two
    _ENV.setdefault("browser", f"Chrome {d.capabilities.get('browserVersion', '?')} (headless)" if not os.environ.get("HEADED")
                    else f"Chrome {d.capabilities.get('browserVersion', '?')}")
    _ENV.setdefault("selenium", selenium.__version__)
    return d


class StepLog:
    """Human-readable record of what a test actually did - rendered into the HTML report."""

    def __init__(self):
        self.steps: List[str] = []
        self.notes: List[str] = []

    def step(self, text: str) -> None:
        self.steps.append(text)

    def note(self, text: str) -> None:
        self.notes.append(text)


@pytest.fixture
def log(request) -> StepLog:
    s = StepLog()
    request.node._steplog = s
    return s


@pytest.fixture
def driver(request, base_url):
    d = _make_driver()
    yield d
    try:
        request.node._shot = d.execute_cdp_cmd("Page.captureScreenshot", {"format": "jpeg", "quality": 55})["data"]   # small evidence images keep the report light
    except Exception:       # noqa: BLE001
        request.node._shot = None
    try:
        request.node._console = [e for e in d.get_log("browser") if e["level"] == "SEVERE"]
    except Exception:       # noqa: BLE001
        request.node._console = []
    d.quit()


# page objects ---------------------------------------------------------------
@pytest.fixture
def login_page(driver, base_url):
    return LoginPage(driver, base_url)


@pytest.fixture
def register_page(driver, base_url):
    return RegisterPage(driver, base_url)


@pytest.fixture
def dashboard(driver, base_url):
    return DashboardPage(driver, base_url)


@pytest.fixture
def employees(driver, base_url):
    return EmployeesPage(driver, base_url)


@pytest.fixture
def trade(driver, base_url):
    return TradePage(driver, base_url)


@pytest.fixture
def orders(driver, base_url):
    return OrdersPage(driver, base_url)


# fast, *pre-authenticated* sessions for tests whose subject is NOT the login form ----------
def _preauth(driver, base_url, api, account) -> None:
    data = api.login(account)
    driver.get(base_url + "/")
    driver.execute_script("localStorage.setItem('nexustrade.token', arguments[0]);"
                          "localStorage.setItem('nexustrade.user', JSON.stringify(arguments[1]));",
                          data["access_token"], data["user"])
    driver.get(base_url + "/#/dashboard")
    driver.refresh()


@pytest.fixture
def admin_session(driver, base_url, api, dashboard):
    _preauth(driver, base_url, api, ADMIN)
    dashboard.wait_loaded()
    return dashboard


@pytest.fixture
def trader_session(driver, base_url, api, dashboard):
    _preauth(driver, base_url, api, TRADER)
    dashboard.wait_loaded()
    return dashboard


# ───────────────────────────── reporting ─────────────────────────────
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)
    if rep.when != "teardown":
        return

    main = getattr(item, "rep_call", None) or getattr(item, "rep_setup", None)
    marker = item.get_closest_marker("tc")
    params = item.callspec.id if hasattr(item, "callspec") else ""
    steplog: StepLog = getattr(item, "_steplog", StepLog())
    shot = getattr(item, "_shot", None)
    failed = main is not None and main.failed
    if failed and shot:
        SHOTS.mkdir(parents=True, exist_ok=True)
        safe = item.nodeid.replace("/", "_").replace("::", "__").replace("[", "_").replace("]", "")
        (SHOTS / f"FAIL_{safe}.jpg").write_bytes(base64.b64decode(shot))
    _RESULTS.append({
        "nodeid": item.nodeid,
        "name": item.name,
        "tc_id": marker.args[0] if marker else "EXTRA",
        "tc_title": marker.args[1] if marker and len(marker.args) > 1 else item.name,
        "expected": (marker.kwargs.get("expected") if marker else None) or "",
        "doc": (item.function.__doc__ or "").strip(),
        "params": params,
        "outcome": "skipped" if (main and main.skipped) else ("failed" if failed else "passed"),
        "duration": round(sum(getattr(getattr(item, f"rep_{w}", None), "duration", 0) for w in ("setup", "call", "teardown")), 2),
        "error": main.longreprtext[-1800:] if failed else "",
        "steps": steplog.steps,
        "notes": steplog.notes,
        "screenshot": shot,
        "console_errors": [e["message"][:200] for e in getattr(item, "_console", [])],
    })


def pytest_sessionfinish(session, exitstatus):
    if not _RESULTS:
        return
    REPORTS.mkdir(parents=True, exist_ok=True)
    meta = {**_ENV, "python": sys.version.split()[0], "generated": time.strftime("%d %b %Y, %H:%M:%S")}
    path = build_report(_RESULTS, meta, REPORTS)
    slim = [{k: v for k, v in r.items() if k != "screenshot"} for r in _RESULTS]
    (REPORTS / "results.json").write_text(json.dumps({"meta": meta, "results": slim}, indent=2))
    print(f"\nHTML report : {path}")
