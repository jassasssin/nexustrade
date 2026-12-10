"""Shared Selenium helpers (Page Object Model base class).

Rules this suite follows
  * locate elements ONLY through the stable `data-testid` hooks the UI exposes (never CSS classes or text);
  * synchronise ONLY with explicit waits (WebDriverWait) - there is no time.sleep() anywhere;
  * page objects hold locators + actions, tests hold the assertions.
"""
from __future__ import annotations

import sys
from typing import Callable, Optional

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

DEFAULT_TIMEOUT = 10
_SELECT_ALL = Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL


def by_testid(testid: str):
    return (By.CSS_SELECTOR, f'[data-testid="{testid}"]')


class BasePage:
    def __init__(self, driver, base_url: str, timeout: float = DEFAULT_TIMEOUT):
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # ── waiting ──────────────────────────────────────────────────────────
    def wait(self, timeout: Optional[float] = None) -> WebDriverWait:
        return WebDriverWait(self.driver, timeout or self.timeout, ignored_exceptions=(StaleElementReferenceException,))

    def until(self, condition: Callable, message: str = "", timeout: Optional[float] = None):
        return self.wait(timeout).until(condition, message)

    # ── element access ───────────────────────────────────────────────────
    def visible(self, testid: str) -> WebElement:
        return self.until(EC.visibility_of_element_located(by_testid(testid)), f"'{testid}' never became visible")

    def present(self, testid: str) -> bool:
        """Non-waiting existence check (use after an action has already settled)."""
        return bool(self.driver.find_elements(*by_testid(testid)))

    def gone(self, testid: str, timeout: Optional[float] = None) -> bool:
        return bool(self.until(EC.invisibility_of_element_located(by_testid(testid)), f"'{testid}' is still visible", timeout))

    def text(self, testid: str) -> str:
        return self.visible(testid).text.strip()

    def click(self, testid: str) -> None:
        self.until(EC.element_to_be_clickable(by_testid(testid)), f"'{testid}' never became clickable").click()

    def type(self, testid: str, text: str) -> None:
        el = self.visible(testid)
        # Robust clear for React-controlled inputs. Two separate calls on purpose: modifier keys stay pressed for the
        # rest of ONE send_keys call, so "Cmd+A, Backspace" in a single call would really send Cmd+Backspace.
        el.send_keys(_SELECT_ALL, "a")
        el.send_keys(Keys.BACKSPACE)
        if text:
            el.send_keys(text)

    def value(self, testid: str) -> str:
        return self.visible(testid).get_attribute("value") or ""

    def choose(self, testid: str, label: str) -> None:
        Select(self.visible(testid)).select_by_visible_text(label)

    # ── navigation ───────────────────────────────────────────────────────
    def open(self, route: str = "") -> None:
        self.driver.get(f"{self.base_url}/{('#/' + route) if route else ''}")

    def local_storage(self, key: str) -> Optional[str]:
        return self.driver.execute_script("return window.localStorage.getItem(arguments[0]);", key)

    def current_hash(self) -> str:
        return self.driver.execute_script("return window.location.hash;")
