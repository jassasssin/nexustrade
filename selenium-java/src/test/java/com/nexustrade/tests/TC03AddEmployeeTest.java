package com.nexustrade.tests;

import java.util.LinkedHashMap;
import java.util.Map;

import org.testng.Assert;
import org.testng.annotations.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.nexustrade.framework.TestAccounts;
import com.nexustrade.framework.TestCase;
import com.nexustrade.framework.TestData;
import com.nexustrade.pages.DashboardPage;
import com.nexustrade.pages.EmployeesPage;
import com.nexustrade.reporting.Steps;

public class TC03AddEmployeeTest extends BaseTest {

    @Test
    @TestCase(id = "TC-03", title = "Add a new employee", requirements = {"REQ-EMP-01"},
            expected = "An administrator fills the Add-employee form; the record is saved, a success toast appears, the headcount grows by one, the new row shows the entered details and it survives a page reload.")
    public void adminAddsANewEmployee() {
        String tok = TestData.letters(6);
        Map<String, String> person = new LinkedHashMap<>();
        person.put("name", "Jordan " + tok);
        person.put("email", "jordan." + tok.toLowerCase() + "@nexustrade.com");
        person.put("position", "Senior Trader");
        person.put("desk", "Derivatives");
        person.put("phone", "+91 98765 43210");
        person.put("status", "Active");
        track(person.get("email"));

        Steps.step("Sign in as admin (pre-authenticated) and open the Employees page");
        DashboardPage dashboard = signedInAs(TestAccounts.ADMIN);
        EmployeesPage employees = new EmployeesPage(driver, baseUrl);
        dashboard.goTo("employees");
        employees.waitLoaded();
        int before = employees.count();
        Steps.note("headcount before: " + before);

        Steps.step("Click 'Add employee' - the form opens");
        employees.openAddForm();

        Steps.step("Fill in the form for " + person.get("name") + " (" + person.get("position") + ", " + person.get("desk") + ")");
        employees.fillForm(person);

        Steps.step("Submit the form");
        employees.submitForm();

        Steps.step("Verify the success toast and that the modal closes");
        Assert.assertTrue(employees.toastText().contains("Employee added"));
        employees.waitFormClosed();

        Steps.step("Verify the new row and the updated headcount");
        Map<String, String> row = employees.row(person.get("email"));
        Steps.note("row: " + row);
        Map<String, String> expected = new LinkedHashMap<>();
        expected.put("name", person.get("name"));
        expected.put("email", person.get("email"));
        expected.put("position", person.get("position"));
        expected.put("desk", person.get("desk"));
        expected.put("status", "Active");
        Assert.assertEquals(row, expected);
        employees.until(d -> employees.count() == before + 1, "headcount did not increase by exactly one");

        Steps.step("Cross-check the backend database via the REST API");
        JsonNode stored = api.findEmployee(person.get("email")).orElseThrow(() -> new AssertionError("the employee was not persisted"));
        Assert.assertEquals(stored.get("name").asText(), person.get("name"));
        Assert.assertEquals(stored.get("position").asText(), person.get("position"));
        Assert.assertEquals(stored.get("desk").asText(), person.get("desk"));
        Assert.assertEquals(stored.get("phone").asText(), person.get("phone"));

        Steps.step("Reload the page and confirm the record is still listed (persistence)");
        driver.navigate().refresh();
        employees.waitLoaded();
        employees.search(tok);
        employees.until(d -> employees.hasRow(person.get("email")), "new employee missing after reload");
    }
}
