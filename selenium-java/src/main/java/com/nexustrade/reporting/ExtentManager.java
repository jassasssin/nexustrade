package com.nexustrade.reporting;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.aventstack.extentreports.ExtentReports;
import com.aventstack.extentreports.reporter.ExtentSparkReporter;
import com.aventstack.extentreports.reporter.configuration.Theme;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nexustrade.framework.Config;

/** Owns the single ExtentReports instance (Spark HTML report) and the machine-readable results.json. */
public final class ExtentManager {
    private static ExtentReports extent;
    private static final List<Map<String, Object>> RESULTS = Collections.synchronizedList(new ArrayList<>());
    private static final Map<String, String> SYSTEM_INFO = new LinkedHashMap<>();

    private ExtentManager() {}

    public static Path reportDir() {
        return Paths.get(Config.get("report.dir", "target/extent-report")).toAbsolutePath();
    }

    public static synchronized ExtentReports get() {
        if (extent == null) {
            try {
                Path shots = reportDir().resolve("screenshots");      // every run starts with a clean evidence folder
                if (Files.exists(shots)) {
                    try (java.util.stream.Stream<Path> walk = Files.walk(shots)) {
                        walk.sorted(java.util.Comparator.reverseOrder()).forEach(p -> p.toFile().delete());
                    }
                }
                Files.createDirectories(reportDir());
            } catch (IOException e) {
                throw new IllegalStateException(e);
            }
            ExtentSparkReporter spark = new ExtentSparkReporter(reportDir().resolve("ExtentReport.html").toString());
            spark.config().setTheme(Theme.DARK);
            spark.config().setDocumentTitle("NexusTrade - Selenium Test Report");
            spark.config().setReportName("NexusTrade - 6 critical scenarios (Selenium | Java | TestNG | POM)");
            spark.config().setTimeStampFormat("dd MMM yyyy, HH:mm:ss");
            extent = new ExtentReports();
            extent.attachReporter(spark);
            extent.setSystemInfo("Application", "NexusTrade v2");
            extent.setSystemInfo("Java", System.getProperty("java.version"));
            extent.setSystemInfo("OS", System.getProperty("os.name") + " " + System.getProperty("os.arch"));
        }
        return extent;
    }

    public static void systemInfo(String key, String value) {
        if (SYSTEM_INFO.put(key, value) == null) get().setSystemInfo(key, value);
    }

    public static void record(Map<String, Object> result) {
        RESULTS.add(result);
    }

    public static synchronized void flush() {
        if (extent != null) extent.flush();
        try {
            Path out = Paths.get(Config.get("results.dir", "target/results")).toAbsolutePath();
            Files.createDirectories(out);
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("tool", "selenium-java");
            doc.put("system", SYSTEM_INFO);
            doc.put("results", new ArrayList<>(RESULTS));
            new ObjectMapper().writerWithDefaultPrettyPrinter().writeValue(out.resolve("selenium-java-results.json").toFile(), doc);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }
}
