package com.nexustrade.tests;

import org.testng.Assert;
import org.testng.annotations.DataProvider;
import org.testng.annotations.Test;

import com.nexustrade.framework.TestAccounts;
import com.nexustrade.framework.TestCase;
import com.nexustrade.pages.DashboardPage;
import com.nexustrade.pages.LoginPage;
import com.nexustrade.reporting.Steps;

public class TC01InvalidLoginTest extends BaseTest {

    @DataProvider(name = "invalidCredentials")
    public Object[][] invalidCredentials() {
        return new Object[][]{
                {"valid-email-wrong-password", TestAccounts.ADMIN.email(), "Wrong@Pass99"},
                {"unknown-email", "nobody@nexustrade.com", TestAccounts.ADMIN.password()},
                {"password-differs-only-in-case", TestAccounts.ADMIN.email(), "admin@123"},
                {"another-users-password", TestAccounts.ADMIN.email(), TestAccounts.TRADER.password()},
        };
    }

    @Test(dataProvider = "invalidCredentials")
    @TestCase(id = "TC-01", title = "Reject login with invalid credentials", requirements = {"REQ-AUTH-02"},
            expected = "The user stays on the login page, sees a generic 'Invalid email or password' error, no session is created and the dashboard is never shown.")
    public void invalidCredentialsAreRejected(String caseName, String email, String password) {
        LoginPage login = new LoginPage(driver, baseUrl);
        DashboardPage dashboard = new DashboardPage(driver, baseUrl);

        Steps.step("Open the NexusTrade login page");
        login.load();

        Steps.step("Enter e-mail '" + email + "' and a " + password.length() + "-character password, press Sign in");
        login.signIn(email, password);

        Steps.step("Wait for the error banner");
        String banner = login.errorBanner();
        Steps.note("banner text: '" + banner + "'");
        Assert.assertEquals(banner, "Invalid email or password", "the message must be generic - it must not reveal which field was wrong");

        Steps.step("Verify the user is still on the login page and was NOT signed in");
        Assert.assertTrue(login.isDisplayed());
        Assert.assertFalse(dashboard.isSignedIn(), "the application shell must not be shown");
        Assert.assertNull(login.storedToken(), "no session token may be stored after a failed login");
        Assert.assertEquals(login.loginRequestsSent(), 1, "exactly one login request should have reached the server");

        Steps.step("Edit the e-mail field and verify the stale error disappears");
        login.typeEmail(email + "x");
        login.waitUntilGone("login-error");
    }
}
