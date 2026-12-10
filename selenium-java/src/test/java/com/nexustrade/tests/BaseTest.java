package com.nexustrade.tests;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;
import org.testng.annotations.AfterMethod;
import org.testng.annotations.AfterSuite;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.BeforeSuite;
import org.testng.annotations.Listeners;

import com.fasterxml.jackson.databind.JsonNode;
import com.nexustrade.framework.ApiClient;
import com.nexustrade.framework.AppServer;
import com.nexustrade.framework.DriverFactory;
import com.nexustrade.framework.TestAccounts;
import com.nexustrade.pages.DashboardPage;
import com.nexustrade.reporting.ExtentManager;
import com.nexustrade.reporting.TestListener;

/** Suite lifecycle: start the app once, a fresh browser per test, clean up any data a test created. */
@Listeners(TestListener.class)
public abstract class BaseTest {
    protected WebDriver driver;
    protected String baseUrl;
    protected ApiClient api;
    private final List<String> createdEmployees = new ArrayList<>();

    @BeforeSuite(alwaysRun = true)
    public void startApplication() throws Exception {
        ExtentManager.systemInfo("Target", AppServer.start());
    }

    @AfterSuite(alwaysRun = true)
    public void stopApplication() {
        ExtentManager.flush();
        AppServer.stop();
    }

    @BeforeMethod(alwaysRun = true)
    public void openBrowser() {
        baseUrl = AppServer.baseUrl();
        api = new ApiClient(baseUrl);
        driver = DriverFactory.create();
        ExtentManager.systemInfo("Browser", "Chrome " + DriverFactory.browserVersion());
    }

    @AfterMethod(alwaysRun = true)
    public void closeBrowser() {
        try {
            for (String email : createdEmployees) api.findEmployee(email).ifPresent(e -> api.deleteEmployee(e.get("id").asText()));
        } finally {
            createdEmployees.clear();
            DriverFactory.quit();
        }
    }

    /**
     * Pre-authenticated session for tests whose subject is NOT the login form (the login form itself is exercised
     * by TC-01, TC-02 and TC-06): obtain a token through the API and place it in the browser's localStorage.
     */
    protected DashboardPage signedInAs(TestAccounts.Account account) {
        ApiClient.LoginResult r = api.login(account);
        driver.get(baseUrl + "/");
        ((JavascriptExecutor) driver).executeScript(
                "localStorage.setItem('nexustrade.token', arguments[0]); localStorage.setItem('nexustrade.user', arguments[1]);",
                r.token(), r.userJson());
        driver.get(baseUrl + "/#/dashboard");
        driver.navigate().refresh();
        return new DashboardPage(driver, baseUrl).waitLoaded();
    }

    /** Creates an employee through the API (test data); it is deleted again after the test. */
    protected JsonNode createEmployee(String name, String position, String desk, String status) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("email", name.toLowerCase().replace(' ', '.') + "." + UUID.randomUUID().toString().substring(0, 6) + "@nexustrade.com");
        body.put("position", position);
        body.put("desk", desk);
        body.put("status", status);
        body.put("phone", null);
        JsonNode emp = api.createEmployee(body);
        createdEmployees.add(emp.get("email").asText());
        return emp;
    }

    protected void track(String email) {
        createdEmployees.add(email);
    }
}
