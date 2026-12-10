package com.nexustrade.tests;

import org.testng.Assert;
import org.testng.annotations.DataProvider;
import org.testng.annotations.Test;

import com.nexustrade.framework.TestCase;
import com.nexustrade.pages.DashboardPage;
import com.nexustrade.pages.LoginPage;
import com.nexustrade.reporting.Steps;

public class TC06LoginValidationTest extends BaseTest {

    @DataProvider(name = "invalidInput")
    public Object[][] invalidInput() {
        // case name, e-mail, password, expected e-mail error (null = none), expected password error (null = none)
        return new Object[][]{
                {"both-fields-empty", "", "", "Email is required", "Password is required"},
                {"email-only-whitespace", "   ", "Password123", "Email is required", null},
                {"email-without-at-sign", "not-an-email", "Password123", "Enter a valid email address", null},
                {"email-without-domain-suffix", "admin@nexustrade", "Password123", "Enter a valid email address", null},
                {"sql-injection-style-email", "' OR '1'='1", "Password123", "Enter a valid email address", null},
                {"password-too-short", "admin@nexustrade.com", "abc", null, "Password must be at least 8 characters"},
                {"password-empty", "admin@nexustrade.com", "", null, "Password is required"},
        };
    }

    @Test(dataProvider = "invalidInput")
    @TestCase(id = "TC-06", title = "Check login form validation", requirements = {"REQ-AUTH-03"},
            expected = "Invalid input is stopped in the browser with a precise inline message per field - no request is sent to the server and no session is created.")
    public void invalidInputIsBlockedWithInlineErrors(String caseName, String email, String password, String emailError, String passwordError) {
        LoginPage login = new LoginPage(driver, baseUrl);
        DashboardPage dashboard = new DashboardPage(driver, baseUrl);

        Steps.step("Open the login page");
        login.load();

        Steps.step("Enter e-mail '" + email + "' and a " + password.length() + "-character password, then press Sign in");
        login.enterCredentials(email, password);
        login.submit();

        Steps.step("Verify the inline messages");
        if (emailError != null) login.until(d -> emailError.equals(login.emailError()), "expected e-mail error '" + emailError + "'");
        if (passwordError != null) login.until(d -> passwordError.equals(login.passwordError()), "expected password error '" + passwordError + "'");
        Steps.note("e-mail error: " + login.emailError() + " | password error: " + login.passwordError());
        Assert.assertEquals(login.emailError(), emailError);
        Assert.assertEquals(login.passwordError(), passwordError);

        Steps.step("Verify nothing was sent to the server and the user was not signed in");
        Assert.assertEquals(login.loginRequestsSent(), 0, "validation must stop the request in the browser");
        Assert.assertFalse(login.hasErrorBanner(), "client-side validation must not produce the server error banner");
        Assert.assertTrue(login.isDisplayed());
        Assert.assertFalse(dashboard.isSignedIn());
        Assert.assertNull(login.storedToken());
    }

    @Test
    @TestCase(id = "TC-06", title = "Check login form validation - errors clear when corrected", requirements = {"REQ-AUTH-03"},
            expected = "Each inline error disappears as soon as its field is corrected.")
    public void errorsClearWhenInputIsCorrected() {
        LoginPage login = new LoginPage(driver, baseUrl);
        Steps.step("Submit an empty form to raise both errors");
        login.load();
        login.submit();
        login.until(d -> login.emailError() != null && login.passwordError() != null, "errors not shown");

        Steps.step("Type a valid e-mail - its error disappears while the password error remains");
        login.typeEmail("admin@nexustrade.com");
        login.until(d -> login.emailError() == null, "e-mail error did not clear");
        Assert.assertEquals(login.passwordError(), "Password is required");

        Steps.step("Type a valid password - the last error disappears");
        login.typePassword("Admin@123");
        login.until(d -> login.passwordError() == null, "password error did not clear");
    }

    @Test
    @TestCase(id = "TC-06", title = "Check login form validation - password visibility toggle", requirements = {"REQ-AUTH-03"},
            expected = "The password is masked by default; the eye icon reveals it and hides it again.")
    public void passwordVisibilityToggle() {
        LoginPage login = new LoginPage(driver, baseUrl);
        Steps.step("Type a password - the field is masked by default");
        login.load();
        login.typePassword("Secret@123");
        Assert.assertEquals(login.passwordInputType(), "password");

        Steps.step("Press the eye icon - the password becomes visible, press again - masked once more");
        login.togglePasswordVisibility();
        login.until(d -> login.passwordInputType().equals("text"), "password was not revealed");
        login.togglePasswordVisibility();
        login.until(d -> login.passwordInputType().equals("password"), "password was not hidden again");
    }
}
