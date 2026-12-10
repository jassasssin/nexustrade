from __future__ import annotations

from typing import Optional

from .base_page import BasePage


class RegisterPage(BasePage):
    """Sign-up card on the signed-out page (route #/register)."""

    def load(self) -> "RegisterPage":
        self.open("register")
        self.visible("register-form")
        return self

    def fill(self, name: str, email: str, password: str, confirm: Optional[str] = None) -> None:
        self.type("reg-name", name)
        self.type("reg-email", email)
        self.type("reg-password", password)
        self.type("reg-confirm", password if confirm is None else confirm)

    def submit(self) -> None:
        self.click("reg-submit")

    def create_account(self, name: str, email: str, password: str, confirm: Optional[str] = None) -> None:
        self.fill(name, email, password, confirm)
        self.submit()

    # ── switching between the two cards ──────────────────────────────────
    def show_register_tab(self) -> None:
        self.click("tab-register")
        self.visible("register-form")

    def show_signin_tab(self) -> None:
        self.click("tab-signin")
        self.visible("login-form")

    def click_signin_link(self) -> None:
        self.click("link-signin")
        self.visible("login-form")

    def click_register_link(self) -> None:
        self.click("link-register")
        self.visible("register-form")

    def is_displayed(self) -> bool:
        return self.present("register-form")

    # ── what the user sees ───────────────────────────────────────────────
    def error(self, field: str) -> Optional[str]:
        """Inline error under a field (name | email | password | confirm), or None."""
        tid = f"reg-{field}-error"
        return self.text(tid) if self.present(tid) else None

    def errors(self) -> dict:
        return {f: self.error(f) for f in ("name", "email", "password", "confirm")}

    def banner(self) -> Optional[str]:
        return self.text("reg-error") if self.present("reg-error") else None

    def strength(self) -> tuple[int, str]:
        el = self.visible("reg-strength")
        return int(el.get_attribute("data-level")), el.text.strip()

    def rule_ok(self, rule: str) -> bool:
        return self.visible(f"pw-rule-{rule}").get_attribute("data-ok") == "true"

    def password_input_type(self) -> str:
        return self.visible("reg-password").get_attribute("type")

    def toggle_password(self) -> None:
        self.click("toggle-reg-password")

    def register_requests_sent(self) -> int:
        return self.driver.execute_script(
            "return performance.getEntriesByType('resource').filter(e => e.name.includes('/auth/register')).length;")
