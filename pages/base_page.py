import time

from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_TIMEOUT = 20


class BasePage:

    def __init__(self, driver, timeout=DEFAULT_TIMEOUT):
        self.driver = driver
        self.wait = WebDriverWait(
            driver,
            timeout,
            ignored_exceptions=[StaleElementReferenceException],
        )

    def wait_visible(self, locator, timeout=None):
        wait = self.wait if timeout is None else WebDriverWait(self.driver, timeout)
        return wait.until(EC.visibility_of_element_located(locator))

    def click(self, locator):
        """Click an element, re-finding it if the list re-renders mid-click."""
        for attempt in range(3):
            element = self.wait.until(EC.element_to_be_clickable(locator))
            try:
                element.click()
                return
            except StaleElementReferenceException:
                if attempt == 2:
                    raise

    def type_text(self, locator, text):
        """Type into a field, re-finding it if the screen re-renders (e.g.
        right after the Google phone-number sheet closes)."""
        for attempt in range(3):
            field = self.wait_visible(locator)
            try:
                field.clear()
                field.send_keys(text)
                return
            except StaleElementReferenceException:
                if attempt == 2:
                    raise

    def wait_until_settled(self, locator):
        """Wait until an element stops moving (e.g. a bottom sheet sliding up)
        and return it. Taps or drags during the animation are ignored or land
        in the wrong place."""
        def settled(d):
            first = d.find_element(*locator).rect
            time.sleep(0.3)
            element = d.find_element(*locator)
            return element if element.rect == first else False
        return self.wait.until(settled, "Element kept moving")

    def click_when_settled(self, locator):
        self.wait_until_settled(locator)
        self.click(locator)

    def is_present(self, locator):
        """Check right now, without waiting."""
        return bool(self.driver.find_elements(*locator))

    def is_visible_within(self, locator, timeout):
        try:
            self.wait_visible(locator, timeout)
            return True
        except TimeoutException:
            return False
