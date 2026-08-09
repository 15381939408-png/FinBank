from __future__ import annotations

import os
import time
from pathlib import Path

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.ui import WebDriverWait


class BasePage:
    def __init__(self, driver, base_url: str, timeout: int = 10):  # type: ignore[no-untyped-def]
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, timeout)
        # UI_ACTION_DELAY is only for a visible teaching/demo run. Element synchronization
        # still relies on explicit WebDriverWait conditions, never on this optional delay.
        self.action_delay = float(os.getenv("UI_ACTION_DELAY", "0"))

    def _demo_pause(self) -> None:
        if self.action_delay > 0:
            time.sleep(self.action_delay)

    def open(self, path: str) -> None:
        self.driver.get(f"{self.base_url}{path}")
        self._demo_pause()

    def find(self, testid: str):  # type: ignore[no-untyped-def]
        return self.wait.until(
            ec.presence_of_element_located((By.CSS_SELECTOR, f'[data-testid="{testid}"]'))
        )

    def find_all(self, testid: str):  # type: ignore[no-untyped-def]
        return self.wait.until(
            ec.presence_of_all_elements_located((By.CSS_SELECTOR, f'[data-testid="{testid}"]'))
        )

    def click(self, testid: str) -> None:
        self.wait.until(
            ec.element_to_be_clickable((By.CSS_SELECTOR, f'[data-testid="{testid}"]'))
        ).click()
        self._demo_pause()

    def type(self, testid: str, value: str, clear: bool = True) -> None:
        element = self.find(testid)
        if clear:
            element.clear()
        element.send_keys(value)
        self._demo_pause()

    def text(self, testid: str) -> str:
        return self.find(testid).text

    def value(self, testid: str) -> str:
        return self.find(testid).get_attribute("value")

    def has_step_mismatch(self, testid: str) -> bool:
        """Return the browser's native HTML validation result for number step precision."""
        return bool(
            self.driver.execute_script(
                "return arguments[0].validity.stepMismatch;", self.find(testid)
            )
        )

    def select_text(self, testid: str, text: str) -> None:
        Select(self.find(testid)).select_by_visible_text(text)
        self._demo_pause()

    def select_value(self, testid: str, value: str) -> None:
        Select(self.find(testid)).select_by_value(value)
        self._demo_pause()

    def visible(self, testid: str) -> bool:
        return self.find(testid).is_displayed()

    def wait_for_text(self, testid: str, text: str) -> None:
        self.wait.until(
            ec.text_to_be_present_in_element((By.CSS_SELECTOR, f'[data-testid="{testid}"]'), text)
        )

    def wait_for_url(self, fragment: str) -> None:
        self.wait.until(ec.url_contains(fragment))

    def hover(self, testid: str) -> None:
        ActionChains(self.driver).move_to_element(self.find(testid)).perform()

    def scroll_into_view(self, testid: str) -> None:
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'});", self.find(testid)
        )

    def screenshot(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.driver.save_screenshot(str(path))

    def page_source(self) -> str:
        return self.driver.page_source

    def title(self) -> str:
        return self.driver.title

    def current_url(self) -> str:
        return self.driver.current_url
