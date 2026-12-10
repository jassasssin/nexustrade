package com.nexustrade.framework;

/** Demo accounts seeded by the backend on first start. */
public final class TestAccounts {
    public record Account(String email, String password, String name, String role) {}

    public static final Account ADMIN = new Account("admin@nexustrade.com", "Admin@123", "Alex Morgan", "admin");
    public static final Account TRADER = new Account("trader@nexustrade.com", "Trader@123", "Priya Shah", "trader");

    private TestAccounts() {}
}
