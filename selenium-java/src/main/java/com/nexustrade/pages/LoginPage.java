package com.nexustrade.pages;

import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;

public class LoginPage extends BasePage {
    public static final String TOKEN_KEY = "nexustrade.token";

    public LoginPage(WebDriver driver, String baseUrl) {
        super(driver, baseUrl);
    }

    public LoginPage load() {
        log.info("open login page");
        driver.get(baseUrl + "/");
        visible("login-form");
        return this;
    }

    public void enterCredentials(String email, String password) {
        type("login-email", email);
        type("login-password", password);
    }

    public void submit() {
        click("login-submit");
    }

    public void signIn(String email, String password) {
        enterCredentials(email, password);
        submit();
    }

    public void clickDemoAccount(String role) {
        click("demo-" + role);
    }

    public void togglePasswordVisibility() {
        click("toggle-password");
    }

    public String passwordInputType() {
        return visible("login-password").getAttribute("type");
    }

    // ── what the user sees ───────────────────────────────────────────────
    public boolean isDisplayed() {
        return present("login-page");
    }

    public String errorBanner() {
        return text("login-error");
    }

    public boolean hasErrorBanner() {
        return present("login-error");
    }

    /** Inline e-mail error, or null when none is shown. */
    public String emailError() {
        return present("email-error") ? text("email-error") : null;
    }

    public String passwordError() {
        return present("password-error") ? text("password-error") : null;
    }

    public String storedToken() {
        return localStorage(TOKEN_KEY);
    }

    public void waitUntilGone(String testId) {
        waitGone(testId);
    }

    public void typeEmail(String email) {
        type("login-email", email);
    }

    public void typePassword(String password) {
        type("login-password", password);
    }

    /** How many POST /auth/login requests the browser really sent (proves client-side blocking). */
    public int loginRequestsSent() {
        Object n = ((JavascriptExecutor) driver).executeScript(
                "return performance.getEntriesByType('resource').filter(e => e.name.includes('/auth/login')).length;");
        return ((Number) n).intValue();
    }
}
