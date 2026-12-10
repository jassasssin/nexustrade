package com.nexustrade.reporting;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;

/** Test-level logging: every step goes to the Log4j file/console AND to the Extent report. */
public final class Steps {
    private static final Logger LOG = LogManager.getLogger("steps");

    private Steps() {}

    public static void step(String message) {
        LOG.info("STEP  {}", message);
        ExtentTestManager.info("<b>Step:</b> " + escape(message));
    }

    public static void note(String message) {
        LOG.info("NOTE  {}", message);
        ExtentTestManager.info("<i>Observed:</i> " + escape(message));
    }

    private static String escape(String s) {
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
    }
}
