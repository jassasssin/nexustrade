from __future__ import annotations

from .base_page import BasePage


class DashboardPage(BasePage):
    """The signed-in application shell (top bar + live ticker) and the Dashboard screen."""

    def wait_loaded(self) -> "DashboardPage":
        self.visible("app-shell")
        self.visible("dashboard")
        return self

    # shell / identity
    def heading(self) -> str:
        return self.text("welcome-heading")

    def user_name(self) -> str:
        return self.text("user-name")

    def user_role(self) -> str:
        return self.text("user-role").lower()

    def live_status(self) -> str:
        return self.text("live-status")

    def kpi(self, name: str) -> str:
        return self.text(f"kpi-{name}-value")

    def has_nav(self, route: str) -> bool:
        return self.present(f"nav-{route}")

    def nav_is_active(self, route: str) -> bool:
        return "active" in (self.visible(f"nav-{route}").get_attribute("class") or "")

    def go_to(self, route: str) -> None:
        self.click(f"nav-{route}")

    def sign_out(self) -> None:
        self.click("logout-btn")

    def is_signed_in(self) -> bool:
        return self.present("app-shell")

    def toast_text(self) -> str:
        return self.text("toast")
