package com.nexustrade.framework;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/** Links a test method to a row of the exam test-case sheet; feeds the Extent report and the traceability matrix. */
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface TestCase {
    String id();

    String title();

    String expected();

    /** Requirement ids this test verifies (see deliverables/traceability). */
    String[] requirements() default {};
}
