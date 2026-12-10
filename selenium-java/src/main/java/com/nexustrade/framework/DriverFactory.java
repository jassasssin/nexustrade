package com.nexustrade.framework;

import java.io.File;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.logging.Level;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeDriverService;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.logging.LogType;
import org.openqa.selenium.logging.LoggingPreferences;

/** One fresh Chrome per test (isolated localStorage / session). Selenium Manager supplies the matching chromedriver. */
public final class DriverFactory {
    private static final Logger LOG = LogManager.getLogger(DriverFactory.class);
    private static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();

    private DriverFactory() {}

    public static WebDriver create() {
        ChromeOptions o = new ChromeOptions();
        if (Config.flag("headless", true)) {
            o.addArguments("--headless=new", "--hide-scrollbars");
        }
        o.addArguments("--window-size=1440,900");
        // software WebGL, so the 3D scenes render on any machine / CI box without a GPU
        o.addArguments("--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist");
        if (Config.flag("ci", false)) {
            o.addArguments("--no-sandbox", "--disable-dev-shm-usage");   // required inside Docker containers
        }
        String binary = Config.get("chrome.binary", "");
        if (!binary.isBlank()) o.setBinary(binary);

        // Chrome shows a "password found in a data breach" dialog after logging in with a well-known password
        // (e.g. Trader@123). That dialog silently swallows ALL further mouse/keyboard input, so every later click
        // becomes a no-op. Password manager + leak detection are therefore switched off.
        o.addArguments("--disable-features=PasswordLeakDetection,SafetyCheck");
        o.setExperimentalOption("prefs", Map.of(
                "credentials_enable_service", false,
                "profile.password_manager_enabled", false,
                "profile.password_manager_leak_detection", false));
        o.setExperimentalOption("excludeSwitches", List.of("enable-automation"));

        LoggingPreferences logs = new LoggingPreferences();
        logs.enable(LogType.BROWSER, Level.ALL);
        o.setCapability("goog:loggingPrefs", logs);

        // Normally Selenium Manager downloads a matching chromedriver. Where that is impossible (e.g. Linux arm64 containers:
        // Chrome for Testing has no such build) point at an installed one: -Dchromedriver.path=/usr/bin/chromedriver
        String driverPath = Config.get("chromedriver.path", "");
        WebDriver driver = driverPath.isBlank()
                ? new ChromeDriver(o)
                : new ChromeDriver(new ChromeDriverService.Builder().usingDriverExecutable(new File(driverPath)).build(), o);
        driver.manage().timeouts().implicitlyWait(Duration.ZERO);          // explicit waits only - never mix the two
        DRIVER.set(driver);
        LOG.info("Chrome started ({})", ((ChromeDriver) driver).getCapabilities().getBrowserVersion());
        return driver;
    }

    public static WebDriver get() {
        return DRIVER.get();
    }

    public static String browserVersion() {
        WebDriver d = DRIVER.get();
        return d == null ? "n/a" : ((ChromeDriver) d).getCapabilities().getBrowserVersion();
    }

    public static void quit() {
        WebDriver d = DRIVER.get();
        if (d != null) {
            try {
                d.quit();
            } catch (Exception e) {
                LOG.warn("driver.quit() failed: {}", e.getMessage());
            }
            DRIVER.remove();
        }
    }
}
