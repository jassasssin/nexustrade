package com.nexustrade.reporting;

import java.lang.reflect.Method;
import java.util.LinkedHashMap;
import java.util.Map;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.apache.logging.log4j.ThreadContext;
import org.testng.ITestListener;
import org.testng.ITestResult;

import com.aventstack.extentreports.ExtentTest;
import com.aventstack.extentreports.MediaEntityBuilder;
import com.aventstack.extentreports.markuputils.ExtentColor;
import com.aventstack.extentreports.markuputils.MarkupHelper;
import com.nexustrade.framework.DriverFactory;
import com.nexustrade.framework.TestCase;

/** Creates one Extent node per test, takes a screenshot at the end of EVERY test, and records the outcome. */
public class TestListener implements ITestListener {
    private static final Logger LOG = LogManager.getLogger(TestListener.class);

    private static String label(ITestResult r) {
        Method m = r.getMethod().getConstructorOrMethod().getMethod();
        TestCase tc = m.getAnnotation(TestCase.class);
        String base = tc != null ? tc.id() + " - " + tc.title() : m.getName();
        Object[] p = r.getParameters();
        return p.length > 0 && p[0] instanceof String s ? base + "  [" + s + "]" : base;
    }

    @Override
    public void onTestStart(ITestResult r) {
        Method m = r.getMethod().getConstructorOrMethod().getMethod();
        TestCase tc = m.getAnnotation(TestCase.class);
        String label = label(r);
        ThreadContext.put("test", tc != null ? tc.id() : m.getName());
        ExtentTest t = ExtentTestManager.start(label, tc != null ? "<b>Expected:</b> " + tc.expected() : "", tc != null ? tc.id() : "EXTRA");
        if (tc != null) for (String req : tc.requirements()) t.assignCategory(req);
        LOG.info("===== START  {}", label);
    }

    private void finish(ITestResult r, String status) {
        ExtentTest t = ExtentTestManager.current();
        String shot = ScreenshotUtil.capture(DriverFactory.get(),
                (status + "_" + r.getTestClass().getRealClass().getSimpleName() + "_" + r.getMethod().getMethodName() + "_" + r.getStartMillis()));
        if (t != null) {
            try {
                switch (status) {
                    case "PASS" -> t.pass(MarkupHelper.createLabel("PASSED", ExtentColor.GREEN));
                    case "FAIL" -> t.fail(r.getThrowable());
                    default -> t.skip(r.getThrowable() == null ? "skipped" : r.getThrowable().toString());
                }
                if (shot != null) t.info("Screenshot at end of test", MediaEntityBuilder.createScreenCaptureFromPath(shot).build());
            } catch (Exception e) {
                LOG.warn("Could not attach evidence: {}", e.getMessage());
            }
        }
        Method m = r.getMethod().getConstructorOrMethod().getMethod();
        TestCase tc = m.getAnnotation(TestCase.class);
        Map<String, Object> rec = new LinkedHashMap<>();
        rec.put("id", tc != null ? tc.id() : "EXTRA");
        rec.put("title", tc != null ? tc.title() : m.getName());
        rec.put("case", r.getParameters().length > 0 && r.getParameters()[0] instanceof String s ? s : "");
        rec.put("status", status);
        rec.put("requirements", tc != null ? tc.requirements() : new String[0]);
        rec.put("durationMs", r.getEndMillis() - r.getStartMillis());
        rec.put("error", r.getThrowable() == null ? "" : String.valueOf(r.getThrowable().getMessage()));
        rec.put("screenshot", shot == null ? "" : shot);
        ExtentManager.record(rec);
        LOG.info("===== {}  {}", status, label(r));
        ExtentTestManager.end();
        ThreadContext.remove("test");
    }

    @Override
    public void onTestSuccess(ITestResult r) {
        finish(r, "PASS");
    }

    @Override
    public void onTestFailure(ITestResult r) {
        LOG.error("Test failed: {}", r.getThrowable() == null ? "" : r.getThrowable().getMessage());
        finish(r, "FAIL");
    }

    @Override
    public void onTestSkipped(ITestResult r) {
        finish(r, "SKIP");
    }
}
