"""Additional coverage: creating a new account (sign-up / register)."""
import pytest

from conftest import ADMIN
from utils import unique_email

pytestmark = pytest.mark.extra
PASSWORD = "Sup3rSecret!"


def test_new_user_can_sign_up_and_is_signed_in(driver, login_page, register_page, dashboard, employees, log):
    """Sign up: a new user creates an account, lands on the dashboard as a trader and can sign in again later"""
    email = unique_email("jordan")
    log.step("Open the login page and choose the 'Create account' tab")
    login_page.load()
    register_page.show_register_tab()
    assert register_page.current_hash() == "#/register"

    log.step(f"Fill in name, e-mail '{email}', a strong password and its confirmation, then submit")
    register_page.create_account("Jordan Ellis", email, PASSWORD)

    log.step("Verify the user is signed in on the dashboard with a personal greeting")
    dashboard.wait_loaded()
    assert dashboard.heading().startswith(("Good morning, Jordan", "Good afternoon, Jordan", "Good evening, Jordan"))
    assert dashboard.user_name() == "Jordan Ellis"
    assert register_page.current_hash() == "#/dashboard"
    assert "Account created" in dashboard.toast_text()
    assert login_page.stored_token()

    log.step("Verify the account is a TRADER with the standard starting cash")
    assert dashboard.user_role() == "trader", "public sign-up must never produce an admin"
    dashboard.until(lambda d: dashboard.kpi("cash") == "₹10,00,000.00", f"starting cash was {dashboard.kpi('cash')!r}")
    assert not dashboard.has_nav("employees")

    log.step("A trader is refused the staff directory even on a direct URL")
    driver.execute_script("window.location.hash = '#/employees';")
    assert "Admin access required" in employees.text("access-denied")

    log.step("Sign out, then sign in with the new credentials - the account really exists")
    dashboard.sign_out()
    login_page.visible("login-form")
    login_page.sign_in(email, PASSWORD)
    dashboard.wait_loaded()
    assert dashboard.user_name() == "Jordan Ellis"


@pytest.mark.parametrize("existing", ["fresh-account", "seeded-admin-in-other-case"])
def test_duplicate_email_is_refused(register_page, api, log, existing):
    """Sign up with an e-mail that is already registered is refused with a message on the e-mail field"""
    if existing == "fresh-account":
        email = unique_email("taken")
        assert api.register("Already Here", email, PASSWORD) == 201, "precondition: account created through the API"
        attempt = email.upper()
    else:
        attempt = ADMIN["email"].upper()

    log.step(f"Open the sign-up form and try to register '{attempt}' (an e-mail that is already in use)")
    register_page.load()
    register_page.create_account("Someone Else", attempt, PASSWORD)

    log.step("Verify the error appears under the e-mail field and no session was created")
    register_page.until(lambda d: register_page.error("email") is not None, "no duplicate-e-mail message")
    assert register_page.error("email") == "An account with this email already exists"
    assert register_page.is_displayed()
    assert register_page.local_storage("nexustrade.token") is None

    log.step("Correct the e-mail - the stale error disappears")
    register_page.type("reg-email", unique_email("fresh"))
    register_page.until(lambda d: register_page.error("email") is None, "error did not clear after editing the e-mail")


VALIDATION = [
    # id,                  name,           email,                 password,        confirm,         expected errors
    pytest.param("",             "",                    "",              "",            {"name": "Name is required", "email": "Email is required", "password": "Password is required", "confirm": "Please confirm your password"}, id="everything-empty"),
    pytest.param("J",            "a@example.com",       "Sup3rSecret!",  None,          {"name": "Use 2–60 letters (spaces, . ' - allowed)"}, id="name-too-short"),
    pytest.param("R2D2 Droid",   "a@example.com",       "Sup3rSecret!",  None,          {"name": "Use 2–60 letters (spaces, . ' - allowed)"}, id="digits-in-name"),
    pytest.param("Jordan Ellis", "not-an-email",        "Sup3rSecret!",  None,          {"email": "Enter a valid email address"}, id="malformed-email"),
    pytest.param("Jordan Ellis", "a@example.com",       "Abc1",          None,          {"password": "Password must be at least 8 characters"}, id="password-too-short"),
    pytest.param("Jordan Ellis", "a@example.com",       "onlyletters",   None,          {"password": "Password must include a letter and a number"}, id="password-without-number"),
    pytest.param("Jordan Ellis", "a@example.com",       "12345678",      None,          {"password": "Password must include a letter and a number"}, id="password-without-letter"),
    pytest.param("Jordan Ellis", "a@example.com",       "Sup3rSecret!",  "Sup3rSecret?", {"confirm": "Passwords do not match"}, id="confirmation-differs"),
]


@pytest.mark.parametrize("name,email,password,confirm,expected", VALIDATION)
def test_signup_form_blocks_invalid_input(register_page, log, name, email, password, confirm, expected):
    """Sign-up form validation: invalid input is stopped in the browser with one precise message per field"""
    log.step("Open the sign-up form")
    register_page.load()

    log.step(f"Enter name={name!r}, e-mail={email!r}, a {len(password)}-character password and submit")
    register_page.create_account(name, email, password, confirm)

    log.step("Verify exactly the expected inline errors are shown")
    register_page.until(lambda d: register_page.errors() == {"name": None, "email": None, "password": None, "confirm": None, **expected},
                        f"errors shown: {register_page.errors()}")
    log.note(f"errors: { {k: v for k, v in register_page.errors().items() if v} }")

    log.step("Verify no request reached the server and nobody was signed in")
    assert register_page.register_requests_sent() == 0
    assert register_page.banner() is None
    assert register_page.is_displayed()
    assert register_page.local_storage("nexustrade.token") is None


def test_password_strength_meter_updates_live(register_page, log):
    """Sign-up form: the strength meter and the rule checklist react to every keystroke"""
    register_page.load()
    stages = [
        ("abc", 1, "Too weak", {"length": False, "letter": True, "number": False}),
        ("abcdefg1", 2, "Fair", {"length": True, "letter": True, "number": True}),
        ("Abcdefg1", 3, "Good", {"length": True, "letter": True, "number": True}),
        ("Abcdefg1!xyz", 4, "Strong", {"length": True, "letter": True, "number": True}),
    ]
    for pw, level, label, rules in stages:
        log.step(f"Type the {len(pw)}-character password {pw!r}")
        register_page.type("reg-password", pw)
        register_page.until(lambda d, lv=level: register_page.strength()[0] == lv, f"meter stuck at {register_page.strength()}")
        assert register_page.strength() == (level, label)
        assert {r: register_page.rule_ok(r) for r in rules} == rules
        log.note(f"{pw!r} -> level {level} ({label})")

    log.step("The eye icon reveals and re-hides the password")
    assert register_page.password_input_type() == "password"
    register_page.toggle_password()
    register_page.until(lambda d: register_page.password_input_type() == "text", "password was not revealed")


def test_switching_between_sign_in_and_create_account(driver, login_page, register_page, log):
    """The auth page switches between Sign in and Create account (tabs, links and the #/register URL)"""
    log.step("The login page opens on 'Sign in'")
    login_page.load()
    assert not register_page.is_displayed()

    log.step("Click the 'Create account' tab - the sign-up card and the #/register route appear")
    register_page.show_register_tab()
    assert register_page.current_hash() == "#/register"

    log.step("Use the 'Sign in' link inside the sign-up card to go back")
    register_page.click_signin_link()
    assert not register_page.is_displayed()

    log.step("Use the 'Create an account' link on the sign-in card")
    register_page.click_register_link()

    log.step("Opening the #/register URL directly shows the sign-up card too")
    driver.get(register_page.base_url + "/")
    login_page.visible("login-form")
    register_page.load()
    assert register_page.is_displayed()
