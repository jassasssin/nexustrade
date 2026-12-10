package com.nexustrade.pages;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;

/** Staff directory: list, live search, add / edit modals. */
public class EmployeesPage extends BasePage {
    public EmployeesPage(WebDriver driver, String baseUrl) {
        super(driver, baseUrl);
    }

    private static By rowFor(String email) {
        return By.xpath("//tr[@data-testid='employee-row'][.//span[@data-testid='employee-email' and normalize-space()='" + email + "']]");
    }

    public EmployeesPage waitLoaded() {
        visible("employees-page");
        until(d -> "false".equals(visible("employee-count").getAttribute("data-loading")) && !text("employee-count").contains("Loading"),
                "directory never finished loading");
        return this;
    }

    // ── reading the list ─────────────────────────────────────────────────
    public int count() {
        Matcher m = Pattern.compile("^(\\d+)").matcher(text("employee-count"));
        if (!m.find()) throw new IllegalStateException("unexpected count label: " + text("employee-count"));
        return Integer.parseInt(m.group(1));
    }

    public List<String> names() {
        return driver.findElements(testId("employee-name")).stream().map(e -> e.getText().trim()).toList();
    }

    public boolean hasRow(String email) {
        return !driver.findElements(rowFor(email)).isEmpty();
    }

    public Map<String, String> row(String email) {
        WebElement el = waiter("no row for " + email).until(ExpectedConditions.visibilityOfElementLocated(rowFor(email)));
        Map<String, String> r = new LinkedHashMap<>();
        for (String f : new String[]{"name", "email", "position", "desk", "status"}) {
            r.put(f, el.findElement(testId("employee-" + f)).getText().trim());
        }
        return r;
    }

    public void waitUntilNames(Predicate<List<String>> predicate, String message) {
        until(d -> predicate.test(names()), message);
    }

    public boolean emptyStateVisible() {
        return present("employee-empty");
    }

    public String emptyStateText() {
        return text("employee-empty");
    }

    public String countLabel() {
        return text("employee-count");
    }

    // ── search ───────────────────────────────────────────────────────────
    public void search(String query) {
        type("employee-search", query);
    }

    public void clearSearch() {
        click("search-clear");
    }

    // ── add / edit form ──────────────────────────────────────────────────
    public void openAddForm() {
        click("add-employee-btn");
        visible("employee-modal-add");
    }

    public void openEditForm(String email) {
        WebElement row = waiter("no row for " + email).until(ExpectedConditions.visibilityOfElementLocated(rowFor(email)));
        row.findElement(By.xpath(".//button[starts-with(@data-testid,'edit-')]")).click();
        visible("employee-modal-edit");
    }

    /** Keys: name, email, phone (typed) and position, desk, status (chosen from the dropdown). */
    public void fillForm(Map<String, String> fields) {
        fields.forEach((k, v) -> {
            if (k.equals("position") || k.equals("desk") || k.equals("status")) choose("emp-" + k, v);
            else type("emp-" + k, v);
        });
    }

    public Map<String, String> formValues() {
        Map<String, String> v = new LinkedHashMap<>();
        for (String f : new String[]{"name", "email", "position", "desk", "phone", "status"}) v.put(f, value("emp-" + f));
        return v;
    }

    public void submitForm() {
        click("emp-submit");
    }

    public String fieldError(String field) {
        return present("emp-" + field + "-error") ? text("emp-" + field + "-error") : null;
    }

    public boolean formOpen() {
        return present("employee-form");
    }

    public void waitFormClosed() {
        waitGone("employee-form");
    }
}
