"""Additional coverage: role-based access control and session handling."""
import pytest

pytestmark = pytest.mark.extra


def test_trader_cannot_reach_the_staff_directory(driver, trader_session, employees, log):
    """Role-based access: a trader has no Employees tab and is refused on a direct URL"""
    log.step("Signed in as the trader - the navigation bar must not offer 'Employees'")
    assert trader_session.user_role() == "trader"
    assert not trader_session.has_nav("employees")

    log.step("Force the route #/employees directly in the address bar")
    driver.execute_script("window.location.hash = '#/employees';")

    log.step("Verify the 'Admin access required' screen is shown instead of any employee data")
    assert "Admin access required" in employees.text("access-denied")
    assert not employees.present("employee-table")


def test_logout_ends_the_session(driver, base_url, admin_session, login_page, log):
    """Sign out clears the session and private pages stay protected afterwards"""
    log.step("Signed in as admin - press the sign-out button")
    admin_session.sign_out()

    log.step("Verify the login page is back and the token was removed from storage")
    login_page.visible("login-form")
    assert login_page.stored_token() is None

    log.step("Try to open a private page directly - the login page must be shown again")
    driver.get(f"{base_url}/#/portfolio")
    driver.refresh()
    login_page.visible("login-form")
    assert not admin_session.is_signed_in()


def test_session_survives_a_page_reload(driver, admin_session, log):
    """The signed-in session persists across a browser reload"""
    log.step("Reload the page while signed in")
    driver.refresh()
    log.step("Verify the user is still signed in (no new login needed)")
    admin_session.wait_loaded()
    assert admin_session.user_name() == "Alex Morgan"


def test_tampered_token_is_rejected(driver, base_url, admin_session, login_page, log):
    """A forged / expired token is rejected by the server and the user is sent back to login"""
    log.step("Overwrite the stored JWT with garbage and reload")
    driver.execute_script("localStorage.setItem('nexustrade.token', 'forged.token.value');")
    driver.refresh()
    log.step("Verify the first authenticated API call returns 401 and the app drops to the login page")
    login_page.visible("login-form")
    assert login_page.stored_token() is None
