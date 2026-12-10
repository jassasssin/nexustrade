"""TC-04 - Search employee by name."""
import pytest

from utils import rand_letters

pytestmark = pytest.mark.tc(
    "TC-04", "Search employee by name",
    expected="Typing a name filters the directory live (case-insensitive, partial match); only matching employees "
             "remain and the count label follows; an unknown name shows an empty state; clearing restores the full list.")


def test_search_filters_the_directory_by_name(admin_session, employees, employee_factory, log):
    tok_a, tok_b = rand_letters(), rand_letters(7)
    log.step("Create two employees with unique names through the API (test data)")
    a = employee_factory(f"Quentin {tok_a}")
    b = employee_factory(f"Rosalind {tok_b}")

    log.step("Open the Employees page and record the full list size")
    admin_session.go_to("employees")
    employees.wait_loaded()
    employees.until(lambda d: employees.has_row(a["email"]) and employees.has_row(b["email"]), "test data not listed")
    full = employees.count()
    log.note(f"full directory: {full} employees")

    log.step(f"Search the lowercase surname '{tok_a.lower()}' - exactly one match expected")
    employees.search(tok_a.lower())
    employees.wait_until_names(lambda n: n == [a["name"]], "search did not narrow the list to the one match")
    employees.until(lambda d: employees.text("employee-count") == "1 employee", "count label should read '1 employee'")

    log.step(f"Search is case-insensitive: '{tok_b.upper()}' finds {b['name']}")
    employees.search(tok_b.upper())
    employees.wait_until_names(lambda n: n == [b["name"]], "uppercase query found the wrong rows")

    log.step("Partial first name 'quent' matches Quentin only")
    employees.search("quent")
    employees.wait_until_names(lambda n: a["name"] in n and b["name"] not in n, "partial search failed")

    log.step("Search for a name that does not exist")
    employees.search("zzzzqx")
    employees.until(lambda d: employees.empty_state_visible(), "empty state never appeared")
    assert "zzzzqx" in employees.empty_state_text()
    assert employees.names() == []
    employees.until(lambda d: employees.text("employee-count") == "0 employees", "count label should read '0 employees'")

    log.step("Clear the search - the full directory returns")
    employees.clear_search()
    employees.until(lambda d: employees.count() == full, "full list was not restored after clearing the search")
    assert not employees.empty_state_visible()
