"""TC-03 - Add a new employee."""
import pytest

from utils import rand_letters

pytestmark = pytest.mark.tc(
    "TC-03", "Add a new employee",
    expected="An administrator fills the Add-employee form; the record is saved, a success toast appears, the "
             "headcount grows by one, the new row shows the entered details and it survives a page reload.")


def test_admin_adds_a_new_employee(driver, admin_session, employees, api, employees_to_cleanup, log):
    tok = rand_letters()
    person = {"name": f"Jordan {tok}", "email": f"jordan.{tok.lower()}@nexustrade.com",
              "position": "Senior Trader", "desk": "Derivatives", "phone": "+91 98765 43210", "status": "Active"}
    employees_to_cleanup.append(person["email"])

    log.step("Sign in as admin (pre-authenticated) and open the Employees page")
    admin_session.go_to("employees")
    employees.wait_loaded()
    before = employees.count()
    log.note(f"headcount before: {before}")

    log.step("Click 'Add employee' - the form opens")
    employees.open_add_form()

    log.step(f"Fill in the form for {person['name']} ({person['position']}, {person['desk']})")
    employees.fill_form(**person)

    log.step("Submit the form")
    employees.submit_form()

    log.step("Verify the success toast and that the modal closes")
    assert "Employee added" in admin_session.toast_text()
    employees.wait_form_closed()

    log.step("Verify the new row and the updated headcount")
    row = employees.wait_for_row(person["email"])
    log.note(f"row: {row}")
    assert row == {"name": person["name"], "email": person["email"], "position": person["position"],
                   "desk": person["desk"], "status": "Active"}
    employees.until(lambda d: employees.count() == before + 1, "headcount did not increase by exactly one")

    log.step("Cross-check the backend database via the REST API")
    stored = api.find_employee(person["email"])
    assert stored is not None, "the employee was not persisted"
    assert (stored["name"], stored["position"], stored["desk"], stored["phone"]) == (
        person["name"], person["position"], person["desk"], person["phone"])

    log.step("Reload the page and confirm the record is still listed (persistence)")
    driver.refresh()
    employees.wait_loaded()
    employees.search(tok)
    employees.until(lambda d: employees.has_row(person["email"]), "new employee missing after reload")
