package com.nexustrade.pages;

import org.openqa.selenium.WebDriver;

/** The signed-in application shell (top bar) and the Dashboard screen. */
public class DashboardPage extends BasePage {
    public DashboardPage(WebDriver driver, String baseUrl) {
        super(driver, baseUrl);
    }

    public DashboardPage waitLoaded() {
        visible("app-shell");
        visible("dashboard");
        return this;
    }

    public String heading() {
        return text("welcome-heading");
    }

    public String userName() {
        return text("user-name");
    }

    public String userRole() {
        return text("user-role").toLowerCase();
    }

    public String liveStatus() {
        return text("live-status");
    }

    public String buyingPower() {
        return text("buying-power");
    }

    public String kpi(String name) {
        return text("kpi-" + name + "-value");
    }

    public boolean hasNav(String route) {
        return present("nav-" + route);
    }

    public boolean navIsActive(String route) {
        String cls = visible("nav-" + route).getAttribute("class");
        return cls != null && cls.contains("active");
    }

    public void goTo(String route) {
        click("nav-" + route);
    }

    public void signOut() {
        click("logout-btn");
    }

    public boolean isSignedIn() {
        return present("app-shell");
    }
}
