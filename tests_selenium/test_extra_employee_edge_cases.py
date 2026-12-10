"""Additional coverage: employee directory edge cases (duplicates, validation, delete, filter)."""
import pytest

from utils import rand_letters

pytestmark = pytest.mark.extra


def test_duplicate_email_is_rejected(admin_session, employees, employee_factory, log):
    """Adding an employee with an e-mail that already exists is rejected by the server"""
    existing = employee_factory(f"Marcus {rand_letters()}")
    admin_session.go_to("employees")
    employees.wait_loaded()
    before = employees.count()

    log.step("Open the Add form and use an e-mail that already belongs to someone else")
    employees.open_add_form()
    employees.fill_form(name="Duplicate Dave", email=existing["email"], position="Trader", desk="Equities")
    employees.submit_form()

    log.step("Verify the server error is shown in the form, the dialog stays open and the headcount is unchanged")
    employees.until(lambda d: employees.present("emp-form-error"), "no error banner")
    assert "already exists" in employees.form_banner()
    assert employees.form_open()
    employees.cancel_form()
    employees.wait_form_closed()
    assert employees.count() == before


def test_add_form_validates_every_required_field(admin_session, employees, log):
    """The Add form blocks an empty submit and names every missing field"""
    admin_session.go_to("employees")
    employees.wait_loaded()
    before = employees.count()

    log.step("Open the Add form and press 'Add employee' without typing anything")
    employees.open_add_form()
    employees.submit_form()

    log.step("Verify one inline message per required field")
    employees.until(lambda d: employees.field_error("name") and employees.field_error("email"), "errors not shown")
    assert employees.field_error("name") == "Name is required"
    assert employees.field_error("email") == "Email is required"
    assert employees.field_error("position") == "Choose a position"
    assert employees.field_error("desk") == "Choose a desk"

    log.step("Enter a malformed e-mail and phone number - format errors are reported")
    employees.fill_form(name="Valid Name", email="not-an-email", phone="12ab")
    employees.submit_form()
    employees.until(lambda d: employees.field_error("email") == "Enter a valid email address", "e-mail format error missing")
    assert employees.field_error("phone") == "Enter a valid phone number"

    log.step("Cancel - nothing was created")
    employees.cancel_form()
    employees.wait_form_closed()
    assert employees.count() == before


def test_delete_employee_requires_confirmation(admin_session, employees, employee_factory, api, log):
    """Deleting an employee asks for confirmation; 'Keep' aborts, 'Remove' deletes"""
    tok = rand_letters()
    emp = employee_factory(f"Delete {tok}")
    admin_session.go_to("employees")
    employees.wait_loaded()
    employees.search(tok)
    employees.until(lambda d: employees.has_row(emp["email"]), "row missing")

    log.step("Open the delete dialog and choose 'Keep' - the employee must remain")
    employees.open_delete_dialog(emp["email"])
    employees.click("delete-cancel")
    employees.gone("delete-modal")
    assert employees.has_row(emp["email"])

    log.step("Open the dialog again and confirm 'Remove'")
    employees.open_delete_dialog(emp["email"])
    employees.confirm_delete()

    log.step("Verify the toast, the vanished row and that the database no longer has the record")
    assert "Employee removed" in admin_session.toast_text()
    employees.until(lambda d: not employees.has_row(emp["email"]), "row still listed")
    assert api.find_employee(emp["email"]) is None


def test_desk_filter_narrows_the_list(admin_session, employees, log):
    """The desk chips filter the directory to a single desk"""
    admin_session.go_to("employees")
    employees.wait_loaded()
    full = employees.count()

    log.step("Click the 'Risk' desk chip")
    employees.filter_desk("Risk")

    log.step("Verify every visible row belongs to the Risk desk and the list got shorter")
    employees.until(lambda d: 0 < employees.count() < full, "filter did not narrow the list")
    desks = {e.text.strip() for e in employees.driver.find_elements("css selector", '[data-testid="employee-desk"]')}
    log.note(f"desks visible: {desks}")
    assert desks == {"Risk"}

    log.step("Click 'All desks' - the full list returns")
    employees.filter_desk(None)
    employees.until(lambda d: employees.count() == full, "list not restored")
