package com.nexustrade.framework;

import java.util.concurrent.ThreadLocalRandom;

public final class TestData {
    private TestData() {}

    /** Letters-only unique token (employee names may not contain digits), e.g. "Qxkzmt". */
    public static String letters(int n) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < n; i++) sb.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        return Character.toUpperCase(sb.charAt(0)) + sb.substring(1);
    }
}
