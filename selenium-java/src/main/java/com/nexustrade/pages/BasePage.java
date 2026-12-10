package com.nexustrade.pages;

import java.time.Duration;
import java.util.function.Function;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.openqa.selenium.By;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.Keys;
import org.openqa.selenium.StaleElementReferenceException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.FluentWait;
import org.openqa.selenium.support.ui.Select;
import org.openqa.selenium.support.ui.WebDriverWait;

import com.nexustrade.framework.Config;

/**
 * Page Object Model base class.
 * Rules: locate ONLY through the stable data-testid hooks the UI exposes; synchronise ONLY with explicit waits
 * (no Thread.sleep anywhere); every user action is written to the Log4j log.
 */
public abstract class BasePage {
    private static final Keys SELECT_ALL = System.getProperty("os.name").toLowerCase().contains("mac") ? Keys.COMMAND : Keys.CONTROL;

    protected final Logger log = LogManager.getLogger(getClass());
    protected final WebDriver driver;
    protected final String baseUrl;

    protected BasePage(WebDriver driver, String baseUrl) {
        this.driver = driver;
        this.baseUrl = baseUrl.replaceAll("/+$", "");
    }

    public static By testId(String id) {
        return By.cssSelector("[data-testid=\"" + id + "\"]");
    }

    // ── waiting ──────────────────────────────────────────────────────────
    protected FluentWait<WebDriver> waiter(String message) {
        return new WebDriverWait(driver, Duration.ofSeconds(Config.number("timeout.seconds", 10)))
                .ignoring(StaleElementReferenceException.class)
                .withMessage(message);
    }

    public <V> V until(Function<WebDriver, V> condition, String message) {
        return waiter(message).until(condition);
    }

    // ── element access ───────────────────────────────────────────────────
    protected WebElement visible(String id) {
        return waiter("'" + id + "' never became visible").until(ExpectedConditions.visibilityOfElementLocated(testId(id)));
    }

    public boolean present(String id) {
        return !driver.findElements(testId(id)).isEmpty();
    }

    protected void waitGone(String id) {
        waiter("'" + id + "' is still visible").until(ExpectedConditions.invisibilityOfElementLocated(testId(id)));
    }

    public String text(String id) {
        return visible(id).getText().trim();
    }

    protected String value(String id) {
        String v = visible(id).getAttribute("value");
        return v == null ? "" : v;
    }

    protected void click(String id) {
        log.info("click  [{}]", id);
        waiter("'" + id + "' never became clickable").until(ExpectedConditions.elementToBeClickable(testId(id))).click();
    }

    protected void type(String id, String text) {
        log.info("type   [{}] <- {}", id, id.contains("password") || id.contains("confirm") ? "********" : "'" + text + "'");
        WebElement el = visible(id);
        // robust clear for React-controlled inputs: select-all + delete, as two separate key sequences
        el.sendKeys(Keys.chord(SELECT_ALL, "a"));
        el.sendKeys(Keys.BACK_SPACE);
        if (!text.isEmpty()) el.sendKeys(text);
    }

    protected void choose(String id, String label) {
        log.info("select [{}] <- '{}'", id, label);
        new Select(visible(id)).selectByVisibleText(label);
    }

    // ── browser state ────────────────────────────────────────────────────
    public String hash() {
        return (String) ((JavascriptExecutor) driver).executeScript("return window.location.hash;");
    }

    public String localStorage(String key) {
        return (String) ((JavascriptExecutor) driver).executeScript("return window.localStorage.getItem(arguments[0]);", key);
    }

    public String toastText() {
        return text("toast");
    }
}
