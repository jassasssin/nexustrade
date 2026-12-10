from __future__ import annotations

from typing import Optional

from .base_page import BasePage


class LoginPage(BasePage):
    TOKEN_KEY = "nexustrade.token"

    def load(self) -> "LoginPage":
        self.open()
        self.visible("login-form")
        return self

    def enter_credentials(self, email: str, password: str) -> None:
        self.type("login-email", email)
        self.type("login-password", password)

    def submit(self) -> None:
        self.click("login-submit")

    def sign_in(self, email: str, password: str) -> None:
        self.enter_credentials(email, password)
        self.submit()

    def toggle_password_visibility(self) -> None:
        self.click("toggle-password")

    def password_input_type(self) -> str:
        return self.visible("login-password").get_attribute("type")

    def click_demo_account(self, role: str) -> None:
        self.click(f"demo-{role}")

    # ── what the user sees ───────────────────────────────────────────────
    def is_displayed(self) -> bool:
        return self.present("login-page")

    def error_banner(self) -> str:
        return self.text("login-error")

    def has_error_banner(self) -> bool:
        return self.present("login-error")

    def email_error(self) -> Optional[str]:
        return self.text("email-error") if self.present("email-error") else None

    def password_error(self) -> Optional[str]:
        return self.text("password-error") if self.present("password-error") else None

    def stored_token(self) -> Optional[str]:
        return self.local_storage(self.TOKEN_KEY)

    def login_requests_sent(self) -> int:
        """How many POST /auth/login requests the browser actually made (proves client-side blocking)."""
        return self.driver.execute_script(
            "return performance.getEntriesByType('resource').filter(e => e.name.includes('/auth/login')).length;"
        )
