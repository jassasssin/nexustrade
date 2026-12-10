package com.nexustrade.tests;

import java.util.List;

import org.testng.Assert;
import org.testng.annotations.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.nexustrade.framework.TestAccounts;
import com.nexustrade.framework.TestCase;
import com.nexustrade.framework.TestData;
import com.nexustrade.pages.DashboardPage;
import com.nexustrade.pages.EmployeesPage;
import com.nexustrade.reporting.Steps;

public class TC04SearchEmployeeTest extends BaseTest {

    @Test
    @TestCase(id = "TC-04", title = "Search employee by name", requirements = {"REQ-EMP-02"},
            expected = "Typing a name filters the directory live (case-insensitive, partial match); only matching employees remain and the count label follows; an unknown name shows an empty state; clearing restores the full list.")
    public void searchFiltersTheDirectoryByName() {
        String tokA = TestData.letters(6), tokB = TestData.letters(7);
        Steps.step("Create two employees with unique names through the API (test data)");
        JsonNode a = createEmployee("Quentin " + tokA, "Trader", "Equities", "Active");
        JsonNode b = createEmployee("Rosalind " + tokB, "Trader", "Equities", "Active");
        String nameA = a.get("name").asText(), nameB = b.get("name").asText();

        Steps.step("Open the Employees page and record the full list size");
        DashboardPage dashboard = signedInAs(TestAccounts.ADMIN);
        EmployeesPage employees = new EmployeesPage(driver, baseUrl);
        dashboard.goTo("employees");
        employees.waitLoaded();
        employees.until(d -> employees.hasRow(a.get("email").asText()) && employees.hasRow(b.get("email").asText()), "test data not listed");
        int full = employees.count();
        Steps.note("full directory: " + full + " employees");

        Steps.step("Search the lowercase surname '" + tokA.toLowerCase() + "' - exactly one match expected");
        employees.search(tokA.toLowerCase());
        employees.waitUntilNames(n -> n.equals(List.of(nameA)), "search did not narrow the list to the one match");
        employees.until(d -> employees.countLabel().equals("1 employee"), "count label should read '1 employee'");

        Steps.step("Search is case-insensitive: '" + tokB.toUpperCase() + "' finds " + nameB);
        employees.search(tokB.toUpperCase());
        employees.waitUntilNames(n -> n.equals(List.of(nameB)), "uppercase query found the wrong rows");

        Steps.step("Partial first name 'quent' matches Quentin only");
        employees.search("quent");
        employees.waitUntilNames(n -> n.contains(nameA) && !n.contains(nameB), "partial search failed");

        Steps.step("Search for a name that does not exist");
        employees.search("zzzzqx");
        employees.until(d -> employees.emptyStateVisible(), "empty state never appeared");
        Assert.assertTrue(employees.emptyStateText().contains("zzzzqx"));
        Assert.assertTrue(employees.names().isEmpty());
        employees.until(d -> employees.countLabel().equals("0 employees"), "count label should read '0 employees'");

        Steps.step("Clear the search - the full directory returns");
        employees.clearSearch();
        employees.until(d -> employees.count() == full, "full list was not restored after clearing the search");
        Assert.assertFalse(employees.emptyStateVisible());
    }
}
