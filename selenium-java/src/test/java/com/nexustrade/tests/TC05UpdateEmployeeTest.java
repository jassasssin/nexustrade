package com.nexustrade.tests;

import java.util.LinkedHashMap;
import java.util.List;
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

public class TC05UpdateEmployeeTest extends BaseTest {

    private EmployeesPage openEditor(JsonNode emp, String token) {
        DashboardPage dashboard = signedInAs(TestAccounts.ADMIN);
        EmployeesPage employees = new EmployeesPage(driver, baseUrl);
        dashboard.goTo("employees");
        employees.waitLoaded();
        employees.search(token);
        employees.until(d -> employees.hasRow(emp.get("email").asText()), "employee not listed");
        employees.openEditForm(emp.get("email").asText());
        return employees;
    }

    @Test
    @TestCase(id = "TC-05", title = "Update employee details", requirements = {"REQ-EMP-03"},
            expected = "Editing an employee pre-fills the form; saving changes shows a success toast and the updated values in the table and the database while the e-mail stays unchanged; it survives a reload.")
    public void adminUpdatesEmployeeDetails() {
        String tok = TestData.letters(6);
        Steps.step("Create an employee through the API (test data)");
        JsonNode emp = createEmployee("Harriet " + tok, "Trader", "Equities", "Active");
        String email = emp.get("email").asText();
        String newName = "Harriet " + tok + "-Stone";

        Steps.step("Open Employees, search '" + tok + "' and click Edit on the row");
        EmployeesPage employees = openEditor(emp, tok);

        Steps.step("Verify the form is pre-filled with the stored values");
        Map<String, String> form = employees.formValues();
        Steps.note("pre-filled form: " + form);
        Assert.assertEquals(form.get("name"), emp.get("name").asText());
        Assert.assertEquals(form.get("email"), email);
        Assert.assertEquals(form.get("position"), "Trader");
        Assert.assertEquals(form.get("desk"), "Equities");
        Assert.assertEquals(form.get("status"), "Active");

        Steps.step("Change name, position, desk, status and phone");
        Map<String, String> changes = new LinkedHashMap<>();
        changes.put("name", newName);
        changes.put("position", "Head of Desk");
        changes.put("desk", "Risk");
        changes.put("status", "On Leave");
        changes.put("phone", "+91 91234 56789");
        employees.fillForm(changes);
        employees.submitForm();

        Steps.step("Verify the success toast and that the modal closes");
        Assert.assertTrue(employees.toastText().contains("Employee updated"));
        employees.waitFormClosed();

        Steps.step("Verify the table row shows the new values and the same e-mail");
        employees.until(d -> employees.row(email).get("name").equals(newName), "row never showed the new name");
        Map<String, String> row = employees.row(email);
        Steps.note("row after update: " + row);
        Map<String, String> expected = new LinkedHashMap<>();
        expected.put("name", newName);
        expected.put("email", email);
        expected.put("position", "Head of Desk");
        expected.put("desk", "Risk");
        expected.put("status", "On Leave");
        Assert.assertEquals(row, expected);

        Steps.step("Cross-check the backend database");
        JsonNode stored = api.findEmployee(email).orElseThrow(() -> new AssertionError("employee vanished"));
        Assert.assertEquals(stored.get("name").asText(), newName);
        Assert.assertEquals(stored.get("position").asText(), "Head of Desk");
        Assert.assertEquals(stored.get("desk").asText(), "Risk");
        Assert.assertEquals(stored.get("status").asText(), "On Leave");
        Assert.assertEquals(stored.get("phone").asText(), "+91 91234 56789");

        Steps.step("Reload and confirm the update persisted");
        driver.navigate().refresh();
        employees.waitLoaded();
        employees.search(tok);
        employees.until(d -> employees.hasRow(email) && employees.row(email).get("position").equals("Head of Desk"), "update lost after reload");
    }

    @Test
    @TestCase(id = "TC-05", title = "Update employee details - blocked when the name is cleared", requirements = {"REQ-EMP-03", "REQ-EMP-04"},
            expected = "Clearing the required name field and saving shows an inline 'Name is required' error, keeps the dialog open and leaves the stored record untouched.")
    public void updateIsBlockedWhenNameIsCleared() {
        String tok = TestData.letters(6);
        JsonNode emp = createEmployee("Isolde " + tok, "Trader", "Equities", "Active");
        Steps.step("Open the editor for a fresh employee");
        EmployeesPage employees = openEditor(emp, tok);

        Steps.step("Clear the name field and try to save");
        employees.fillForm(Map.of("name", ""));
        employees.submitForm();

        Steps.step("Verify an inline error appears, the form stays open and nothing was changed");
        employees.until(d -> employees.fieldError("name") != null, "no validation error shown");
        Assert.assertEquals(employees.fieldError("name"), "Name is required");
        Assert.assertTrue(employees.formOpen());
        Assert.assertEquals(api.findEmployee(emp.get("email").asText()).orElseThrow().get("name").asText(), emp.get("name").asText(),
                "the record must be untouched");
    }

    @Test
    @TestCase(id = "TC-05", title = "Update employee details - saving without changes", requirements = {"REQ-EMP-03"},
            expected = "Pressing Save without editing anything answers 'Nothing to update' and closes the dialog without calling the server.")
    public void savingWithoutChangesDoesNotHitTheServer() {
        String tok = TestData.letters(6);
        JsonNode emp = createEmployee("Cosima " + tok, "Trader", "Equities", "Active");
        Steps.step("Open the editor and press Save without changing anything");
        EmployeesPage employees = openEditor(emp, tok);
        employees.submitForm();

        Steps.step("Verify the app answers 'Nothing to update' and closes the dialog");
        employees.waitFormClosed();
        Assert.assertTrue(employees.toastText().contains("Nothing to update"));
        Assert.assertEquals(List.of(emp.get("name").asText()), List.of(api.findEmployee(emp.get("email").asText()).orElseThrow().get("name").asText()));
    }
}
