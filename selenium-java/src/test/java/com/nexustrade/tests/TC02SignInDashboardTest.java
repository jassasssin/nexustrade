package com.nexustrade.tests;

import java.util.List;
import java.util.logging.Level;

import org.openqa.selenium.logging.LogEntry;
import org.openqa.selenium.logging.LogType;
import org.testng.Assert;
import org.testng.annotations.DataProvider;
import org.testng.annotations.Test;

import com.nexustrade.framework.TestAccounts;
import com.nexustrade.framework.TestCase;
import com.nexustrade.pages.DashboardPage;
import com.nexustrade.pages.LoginPage;
import com.nexustrade.reporting.Steps;

public class TC02SignInDashboardTest extends BaseTest {

    @DataProvider(name = "signInMethods")
    public Object[][] signInMethods() {
        return new Object[][]{{"typed-credentials"}, {"demo-account-button"}};
    }

    @Test(dataProvider = "signInMethods")
    @TestCase(id = "TC-02", title = "Sign in and open dashboard", requirements = {"REQ-AUTH-01", "REQ-DASH-01"},
            expected = "With valid credentials the user is signed in and lands on the live dashboard: personalised greeting, identity chip, KPI cards, live engine status, a stored session token and no JavaScript errors.")
    public void signInOpensDashboard(String method) {
        LoginPage login = new LoginPage(driver, baseUrl);
        DashboardPage dashboard = new DashboardPage(driver, baseUrl);

        Steps.step("Open the NexusTrade login page");
        login.load();
        if (method.equals("typed-credentials")) {
            Steps.step("Type e-mail '" + TestAccounts.ADMIN.email() + "' and the admin password, press Sign in");
            login.signIn(TestAccounts.ADMIN.email(), TestAccounts.ADMIN.password());
        } else {
            Steps.step("Click the 'Admin' demo-account shortcut, then Sign in");
            login.clickDemoAccount("admin");
            login.submit();
        }

        Steps.step("Wait for the dashboard to render");
        dashboard.waitLoaded();

        Steps.step("Verify greeting, identity and navigation");
        String heading = dashboard.heading();
        Steps.note("heading: '" + heading + "', user: '" + dashboard.userName() + "' (" + dashboard.userRole() + ")");
        Assert.assertTrue(heading.matches("^Good (morning|afternoon|evening), Alex.*"), "unexpected greeting: " + heading);
        Assert.assertEquals(dashboard.userName(), TestAccounts.ADMIN.name());
        Assert.assertEquals(dashboard.userRole(), "admin");
        Assert.assertTrue(dashboard.navIsActive("dashboard"));
        Assert.assertTrue(dashboard.hasNav("employees"), "an administrator must see the Employees section");

        Steps.step("Verify the KPI cards settle on the account's real balance (they count up on load, so wait for the final value)");
        for (String kpi : new String[]{"equity", "cash"}) {
            // both must be a real rupee amount (not the "—" placeholder) AND equal each other
            dashboard.until(d -> dashboard.kpi(kpi).matches("₹[\\d,]+\\.\\d{2}") && dashboard.kpi(kpi).equals(dashboard.buyingPower()),
                    "KPI '" + kpi + "' never settled on the account balance shown in the top bar");
        }
        Steps.note("equity " + dashboard.kpi("equity") + " | cash " + dashboard.kpi("cash"));

        Steps.step("Verify the engine is reported LIVE");
        dashboard.until(d -> dashboard.liveStatus().contains("LIVE"), "live indicator never showed LIVE");

        Steps.step("Verify a session token was stored and the console is free of JavaScript errors");
        Assert.assertNotNull(login.storedToken(), "a JWT must be stored after a successful login");
        List<LogEntry> severe = driver.manage().logs().get(LogType.BROWSER).getAll().stream()
                .filter(e -> e.getLevel().equals(Level.SEVERE)).toList();
        Assert.assertTrue(severe.isEmpty(), "browser console errors: " + severe);
    }
}
