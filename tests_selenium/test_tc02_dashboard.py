"""TC-02 - Sign in and open dashboard."""
import re

import pytest

from conftest import ADMIN

pytestmark = pytest.mark.tc(
    "TC-02", "Sign in and open dashboard",
    expected="With valid credentials the user is signed in and lands on the live dashboard: personalised greeting, "
             "identity chip, KPI cards, live engine status, a stored session token and no JavaScript errors.")


@pytest.mark.parametrize("method", ["typed-credentials", "demo-account-button"])
def test_sign_in_opens_dashboard(driver, login_page, dashboard, log, method):
    log.step("Open the NexusTrade login page")
    login_page.load()

    if method == "typed-credentials":
        log.step(f"Type e-mail '{ADMIN['email']}' and the admin password, press Sign in")
        login_page.sign_in(ADMIN["email"], ADMIN["password"])
    else:
        log.step("Click the 'Admin' demo-account shortcut, then Sign in")
        login_page.click_demo_account("admin")
        login_page.submit()

    log.step("Wait for the dashboard to render")
    dashboard.wait_loaded()

    log.step("Verify greeting, identity and navigation")
    heading = dashboard.heading()
    log.note(f"heading: '{heading}', user: '{dashboard.user_name()}' ({dashboard.user_role()})")
    assert re.match(r"^Good (morning|afternoon|evening), Alex", heading)
    assert dashboard.user_name() == ADMIN["name"]
    assert dashboard.user_role() == "admin"
    assert dashboard.nav_is_active("dashboard")
    assert dashboard.has_nav("employees"), "an administrator must see the Employees section"

    log.step("Verify the KPI cards show formatted rupee values")
    for kpi in ("equity", "cash"):
        value = dashboard.kpi(kpi)
        dashboard.until(lambda d, k=kpi: re.fullmatch(r"₹[\d,]+\.\d{2}", dashboard.kpi(k)) is not None,
                        f"KPI '{kpi}' never settled on a currency value (last: {value!r})")
    log.note(f"equity {dashboard.kpi('equity')} · cash {dashboard.kpi('cash')}")

    log.step("Verify the engine is reported LIVE")
    dashboard.until(lambda d: "LIVE" in dashboard.live_status(), "live indicator never showed LIVE")

    log.step("Verify a session token was stored and the console is free of JavaScript errors")
    assert login_page.stored_token(), "a JWT must be stored after a successful login"
    severe = [e["message"][:160] for e in driver.get_log("browser") if e["level"] == "SEVERE"]
    assert not severe, f"browser console errors: {severe}"
