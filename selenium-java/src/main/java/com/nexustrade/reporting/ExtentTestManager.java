package com.nexustrade.reporting;

import com.aventstack.extentreports.ExtentTest;

/** Holds the Extent node of the test running on this thread. */
public final class ExtentTestManager {
    private static final ThreadLocal<ExtentTest> CURRENT = new ThreadLocal<>();

    private ExtentTestManager() {}

    public static ExtentTest start(String name, String description, String category) {
        ExtentTest t = ExtentManager.get().createTest(name, description).assignCategory(category);
        CURRENT.set(t);
        return t;
    }

    public static ExtentTest current() {
        return CURRENT.get();
    }

    public static void info(String html) {
        ExtentTest t = CURRENT.get();
        if (t != null) t.info(html);
    }

    public static void end() {
        CURRENT.remove();
    }
}
