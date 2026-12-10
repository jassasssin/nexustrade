"""TC-06 - Check login form validation."""
import pytest

pytestmark = pytest.mark.tc(
    "TC-06", "Check login form validation",
    expected="Invalid input is stopped in the browser with a precise inline message per field - no request is sent "
             "to the server - and messages disappear as soon as the input is corrected.")

CASES = [
    # id,                          email,                 password,        expected e-mail error,          expected password error
    pytest.param("",                    "",                "",              "Email is required",            "Password is required",                  id="both-fields-empty"),
    pytest.param("   ",                 "Password123",     "",              "Email is required",            None,                                    id="email-only-whitespace"),
    pytest.param("not-an-email",        "Password123",     "",              "Enter a valid email address",  None,                                    id="email-without-at-sign"),
    pytest.param("admin@nexustrade",    "Password123",     "",              "Enter a valid email address",  None,                                    id="email-without-domain-suffix"),
    pytest.param("' OR '1'='1",         "Password123",     "",              "Enter a valid email address",  None,                                    id="sql-injection-style-email"),
    pytest.param("admin@nexustrade.com", "abc",            "",              None,                           "Password must be at least 8 characters", id="password-too-short"),
    pytest.param("admin@nexustrade.com", "",               "",              None,                           "Password is required",                  id="password-empty"),
]


@pytest.mark.parametrize("email,password,_unused,email_error,password_error", CASES)
def test_invalid_input_is_blocked_with_inline_errors(login_page, dashboard, log, email, password, _unused, email_error, password_error):
    log.step("Open the login page")
    login_page.load()

    log.step(f"Enter e-mail {email!r} and a {len(password)}-character password, then press Sign in")
    login_page.enter_credentials(email, password)
    login_page.submit()

    log.step("Verify the inline messages")
    if email_error:
        login_page.until(lambda d: login_page.email_error() == email_error, f"expected e-mail error {email_error!r}")
    if password_error:
        login_page.until(lambda d: login_page.password_error() == password_error, f"expected password error {password_error!r}")
    log.note(f"e-mail error: {login_page.email_error()!r} · password error: {login_page.password_error()!r}")
    assert login_page.email_error() == email_error
    assert login_page.password_error() == password_error

    log.step("Verify nothing was sent to the server and the user was not signed in")
    assert login_page.login_requests_sent() == 0, "validation must stop the request in the browser"
    assert not login_page.has_error_banner(), "client-side validation must not produce the server error banner"
    assert login_page.is_displayed() and not dashboard.is_signed_in()
    assert login_page.stored_token() is None


def test_errors_clear_when_input_is_corrected(login_page, log):
    log.step("Submit an empty form to raise both errors")
    login_page.load()
    login_page.submit()
    login_page.until(lambda d: login_page.email_error() and login_page.password_error(), "errors not shown")

    log.step("Type a valid e-mail - its error disappears while the password error remains")
    login_page.type("login-email", "admin@nexustrade.com")
    login_page.until(lambda d: login_page.email_error() is None, "e-mail error did not clear")
    assert login_page.password_error() == "Password is required"

    log.step("Type a valid password - the last error disappears")
    login_page.type("login-password", "Admin@123")
    login_page.until(lambda d: login_page.password_error() is None, "password error did not clear")


def test_password_visibility_toggle(login_page, log):
    log.step("Type a password - the field is masked by default")
    login_page.load()
    login_page.type("login-password", "Secret@123")
    assert login_page.password_input_type() == "password"

    log.step("Press the eye icon - the password becomes visible, press again - masked once more")
    login_page.toggle_password_visibility()
    login_page.until(lambda d: login_page.password_input_type() == "text", "password was not revealed")
    login_page.toggle_password_visibility()
    login_page.until(lambda d: login_page.password_input_type() == "password", "password was not hidden again")
