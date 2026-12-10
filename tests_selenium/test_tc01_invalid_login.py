"""TC-01 - Reject login with invalid credentials."""
import pytest

from conftest import ADMIN, TRADER

pytestmark = pytest.mark.tc(
    "TC-01", "Reject login with invalid credentials",
    expected="The user stays on the login page, sees a generic 'Invalid email or password' error, no session is created "
             "and the dashboard is never shown.")

CASES = [
    pytest.param(ADMIN["email"], "Wrong@Pass99", id="valid-email-wrong-password"),
    pytest.param("nobody@nexustrade.com", ADMIN["password"], id="unknown-email"),
    pytest.param(ADMIN["email"], "admin@123", id="password-differs-only-in-case"),
    pytest.param(ADMIN["email"], TRADER["password"], id="another-users-password"),
]


@pytest.mark.parametrize("email,password", CASES)
def test_invalid_credentials_are_rejected(login_page, dashboard, log, email, password):
    log.step("Open the NexusTrade login page")
    login_page.load()

    log.step(f"Enter e-mail '{email}' and password '{'*' * len(password)}' and press Sign in")
    login_page.sign_in(email, password)

    log.step("Wait for the error banner")
    banner = login_page.error_banner()
    log.note(f"banner text: '{banner}'")
    assert banner == "Invalid email or password", "the message must be generic - it must not reveal which field was wrong"

    log.step("Verify the user is still on the login page and was NOT signed in")
    assert login_page.is_displayed()
    assert not dashboard.is_signed_in(), "the application shell must not be shown"
    assert login_page.stored_token() is None, "no session token may be stored after a failed login"
    assert login_page.login_requests_sent() == 1, "exactly one login request should have reached the server"

    log.step("Edit the e-mail field and verify the stale error disappears")
    login_page.type("login-email", email + "x")
    login_page.gone("login-error")
