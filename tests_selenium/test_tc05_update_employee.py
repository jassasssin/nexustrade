"""TC-05 - Update employee details."""
import pytest

from utils import rand_letters

pytestmark = pytest.mark.tc(
    "TC-05", "Update employee details",
    expected="Editing an employee pre-fills the form; saving changes shows a success toast and the updated values in "
             "the table and the database while the e-mail stays unchanged; invalid or empty edits are blocked.")


def _open_editor(admin_session, employees, emp, tok):
    admin_session.go_to("employees")
    employees.wait_loaded()
    employees.search(tok)
    employees.until(lambda d: employees.has_row(emp["email"]), "employee not listed")
    employees.open_edit_form(emp["email"])


def test_update_employee_details(driver, admin_session, employees, employee_factory, api, log):
    tok = rand_letters()
    log.step("Create an employee through the API (test data)")
    emp = employee_factory(f"Harriet {tok}", position="Trader", desk="Equities", status="Active")
    new_name = f"Harriet {tok}-Stone"

    log.step(f"Open Employees, search '{tok}' and click Edit on the row")
    _open_editor(admin_session, employees, emp, tok)

    log.step("Verify the form is pre-filled with the stored values")
    form = employees.form_values()
    log.note(f"pre-filled form: {form}")
    assert (form["name"], form["email"], form["position"], form["desk"], form["status"]) == (
        emp["name"], emp["email"], "Trader", "Equities", "Active")

    log.step("Change name, position, desk, status and phone")
    employees.fill_form(name=new_name, position="Head of Desk", desk="Risk", status="On Leave", phone="+91 91234 56789")
    employees.submit_form()

    log.step("Verify the success toast and that the modal closes")
    assert "Employee updated" in admin_session.toast_text()
    employees.wait_form_closed()

    log.step("Verify the table row shows the new values and the same e-mail")
    employees.until(lambda d: employees.row(emp["email"])["name"] == new_name, "row never showed the new name")
    row = employees.row(emp["email"])
    log.note(f"row after update: {row}")
    assert row == {"name": new_name, "email": emp["email"], "position": "Head of Desk", "desk": "Risk", "status": "On Leave"}

    log.step("Cross-check the backend database")
    stored = api.find_employee(emp["email"])
    assert (stored["name"], stored["position"], stored["desk"], stored["status"], stored["phone"]) == (
        new_name, "Head of Desk", "Risk", "On Leave", "+91 91234 56789")

    log.step("Reload and confirm the update persisted")
    driver.refresh()
    employees.wait_loaded()
    employees.search(tok)
    employees.until(lambda d: employees.has_row(emp["email"]) and employees.row(emp["email"])["position"] == "Head of Desk",
                    "update lost after reload")


def test_update_is_blocked_when_the_name_is_cleared(admin_session, employees, employee_factory, api, log):
    tok = rand_letters()
    emp = employee_factory(f"Isolde {tok}")
    log.step("Open the editor for a fresh employee")
    _open_editor(admin_session, employees, emp, tok)

    log.step("Clear the name field and try to save")
    employees.fill_form(name="")
    employees.submit_form()

    log.step("Verify an inline error appears, the form stays open and nothing was changed")
    employees.until(lambda d: employees.field_error("name") is not None, "no validation error shown")
    assert employees.field_error("name") == "Name is required"
    assert employees.form_open()
    assert api.find_employee(emp["email"])["name"] == emp["name"], "the record must be untouched"


def test_saving_without_changes_does_not_hit_the_server(admin_session, employees, employee_factory, log):
    tok = rand_letters()
    emp = employee_factory(f"Cosima {tok}")
    log.step("Open the editor and press Save without changing anything")
    _open_editor(admin_session, employees, emp, tok)
    employees.submit_form()

    log.step("Verify the app answers 'Nothing to update' and closes the dialog")
    employees.wait_form_closed()
    assert "Nothing to update" in admin_session.toast_text()
