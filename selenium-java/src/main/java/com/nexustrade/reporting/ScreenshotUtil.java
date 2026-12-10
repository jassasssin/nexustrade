package com.nexustrade.reporting;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;

public final class ScreenshotUtil {
    private static final Logger LOG = LogManager.getLogger(ScreenshotUtil.class);

    private ScreenshotUtil() {}

    /** Saves a PNG under <report dir>/screenshots and returns its path relative to the report (for Extent). */
    public static String capture(WebDriver driver, String name) {
        if (driver == null) return null;
        try {
            byte[] png = ((TakesScreenshot) driver).getScreenshotAs(OutputType.BYTES);
            Path dir = ExtentManager.reportDir().resolve("screenshots");
            Files.createDirectories(dir);
            String file = name.replaceAll("[^A-Za-z0-9._-]+", "_") + ".png";
            Files.write(dir.resolve(file), png);
            LOG.info("Screenshot saved: screenshots/{}", file);
            return "screenshots/" + file;
        } catch (IOException | RuntimeException e) {
            LOG.warn("Could not capture screenshot: {}", e.getMessage());
            return null;
        }
    }
}
