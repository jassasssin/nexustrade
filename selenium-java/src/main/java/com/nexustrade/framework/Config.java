package com.nexustrade.framework;

import java.io.InputStream;
import java.util.Properties;

/** Test configuration: -Dkey=value  >  ENV_VAR (key upper-cased, dots -> underscores)  >  config.properties  >  default. */
public final class Config {
    private static final Properties FILE = new Properties();

    static {
        try (InputStream in = Config.class.getResourceAsStream("/config.properties")) {
            if (in != null) FILE.load(in);
        } catch (Exception ignored) {
            // fall back to defaults
        }
    }

    private Config() {}

    public static String get(String key, String fallback) {
        String v = System.getProperty(key);
        if (v == null || v.isBlank()) v = System.getenv(key.toUpperCase().replace('.', '_'));
        if (v == null || v.isBlank()) v = FILE.getProperty(key);
        return (v == null || v.isBlank()) ? fallback : v.trim();
    }

    public static boolean flag(String key, boolean fallback) {
        return Boolean.parseBoolean(get(key, String.valueOf(fallback)));
    }

    public static int number(String key, int fallback) {
        return Integer.parseInt(get(key, String.valueOf(fallback)));
    }
}
