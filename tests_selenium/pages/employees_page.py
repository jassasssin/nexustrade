from __future__ import annotations

import re
from typing import Dict, List, Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from .base_page import BasePage, by_testid


class EmployeesPage(BasePage):
    """Staff directory: list, search, desk filter, add / edit / delete modals."""

    FORM_FIELDS = ("name", "email", "position", "desk", "phone", "status")

    # ── locators built from stable data attributes ───────────────────────
    @staticmethod
    def _row_xpath(email: str) -> str:
        return (f"//tr[@data-testid='employee-row'][.//span[@data-testid='employee-email' "
                f"and normalize-space()='{email}']]")

    def wait_loaded(self) -> "EmployeesPage":
        self.visible("employees-page")
        self.until(lambda d: self.visible("employee-count").get_attribute("data-loading") == "false"
                   and "Loading" not in self.text("employee-count"), "directory never finished loading")
        return self

    # ── reading the list ─────────────────────────────────────────────────
    def count(self) -> int:
        """Number shown in the 'N employees' label."""
        return int(re.match(r"(\d+)", self.text("employee-count")).group(1))

    def names(self) -> List[str]:
        return [e.text.strip() for e in self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="employee-name"]')]

    def has_row(self, email: str) -> bool:
        return bool(self.driver.find_elements(By.XPATH, self._row_xpath(email)))

    def row(self, email: str) -> Dict[str, str]:
        el = self.until(EC.visibility_of_element_located((By.XPATH, self._row_xpath(email))), f"no row for {email}")
        cell = lambda tid: el.find_element(*by_testid(tid)).text.strip()
        return {"name": cell("employee-name"), "email": cell("employee-email"), "position": cell("employee-position"),
                "desk": cell("employee-desk"), "status": cell("employee-status")}

    def wait_for_row(self, email: str) -> Dict[str, str]:
        return self.row(email)

    def wait_until_names(self, predicate, message: str = "list never reached the expected state"):
        return self.until(lambda d: predicate(self.names()), message)

    def empty_state_visible(self) -> bool:
        return self.present("employee-empty")

    def empty_state_text(self) -> str:
        return self.text("employee-empty")

    def headcount_stat(self) -> int:
        return int(self.text("stat-total"))

    # ── search / filter ──────────────────────────────────────────────────
    def search(self, query: str) -> None:
        self.type("employee-search", query)

    def clear_search(self) -> None:
        self.click("search-clear")

    def filter_desk(self, desk: Optional[str]) -> None:
        self.click(f"desk-{desk}" if desk else "desk-all")

    # ── add / edit form ──────────────────────────────────────────────────
    def open_add_form(self) -> None:
        self.click("add-employee-btn")
        self.visible("employee-modal-add")

    def open_edit_form(self, email: str) -> None:
        row = self.until(EC.visibility_of_element_located((By.XPATH, self._row_xpath(email))), f"no row for {email}")
        row.find_element(By.XPATH, ".//button[starts-with(@data-testid,'edit-')]").click()
        self.visible("employee-modal-edit")

    def open_delete_dialog(self, email: str) -> None:
        row = self.until(EC.visibility_of_element_located((By.XPATH, self._row_xpath(email))), f"no row for {email}")
        row.find_element(By.XPATH, ".//button[starts-with(@data-testid,'delete-')]").click()
        self.visible("delete-modal")

    def fill_form(self, **fields: str) -> None:
        for key, val in fields.items():
            if key in ("position", "desk", "status"):
                self.choose(f"emp-{key}", val)
            else:
                self.type(f"emp-{key}", val)

    def form_values(self) -> Dict[str, str]:
        return {k: self.value(f"emp-{k}") for k in self.FORM_FIELDS}

    def submit_form(self) -> None:
        self.click("emp-submit")

    def cancel_form(self) -> None:
        self.click("emp-cancel")

    def field_error(self, field: str) -> Optional[str]:
        return self.text(f"emp-{field}-error") if self.present(f"emp-{field}-error") else None

    def form_banner(self) -> str:
        return self.text("emp-form-error")

    def form_open(self) -> bool:
        return self.present("employee-form")

    def wait_form_closed(self) -> None:
        self.gone("employee-form")

    def confirm_delete(self) -> None:
        self.click("delete-confirm")
