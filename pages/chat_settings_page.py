import os

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage

APP_ID = "com.polo.dating:id/"

# Reports go to Polo's moderation about a real user, so the report form is
# only opened and closed unless this is set to 1.
SUBMIT_REPORTS = os.environ.get("POLO_SUBMIT_REPORTS") == "1"


class ChatSettingsPage(BasePage):
    """Chat Settings: the icon at the top right of a conversation."""

    # ---------- Locators ----------

    OPEN_BUTTON = (AppiumBy.ID, APP_ID + "rightButton")  # in the chat header
    TITLE = (AppiumBy.ID, APP_ID + "title")              # "Chat Settings"
    PERSON_NAME = (AppiumBy.ID, APP_ID + "tvChannelName")
    BACK = (AppiumBy.ID, APP_ID + "leftButton")
    ROW_NAME = (AppiumBy.ID, APP_ID + "tvName")

    # Notifications page
    NOTIFICATIONS_SWITCH = (AppiumBy.ID, APP_ID + "scSwitch")

    # Block / Report forms
    FORM_TITLE = (AppiumBy.ID, APP_ID + "titleTV")        # "Block User?" / "Report"
    FORM_REASON = (AppiumBy.ID, APP_ID + "customCheckBox")
    FORM_SUBMIT = (AppiumBy.ID, APP_ID + "submitBtn")
    FORM_CLOSE = (AppiumBy.ID, APP_ID + "closeIcon")

    BLOCK_REASON = "I don't want to talk to them anymore"  # the mildest reason
    REPORT_REASON = "Other"

    @staticmethod
    def _row(text):
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}tvName" and @text="{text}"]'
            f'/ancestor::*[@resource-id="{APP_ID}vgMenuItem"][1]',
        )

    @staticmethod
    def _reason(text):
        quote = '"' if "'" in text else "'"
        return (AppiumBy.XPATH, f'//*[@resource-id="{APP_ID}customCheckBox" and @text={quote}{text}{quote}]')

    # ---------- Open ----------

    def open(self):
        self.click(self.OPEN_BUTTON)
        WebDriverWait(self.driver, 20, ignored_exceptions=[StaleElementReferenceException]).until(
            lambda d: any(e.text == "Chat Settings" for e in d.find_elements(*self.TITLE)),
            "Chat Settings did not open",
        )
        return self.wait_visible(self.PERSON_NAME).text

    def row_names(self):
        return [e.text for e in self.driver.find_elements(*self.ROW_NAME)]

    # ---------- Notifications ----------

    def notifications_state(self):
        """"On" or "Off", as shown on the Notifications row."""
        return self.driver.find_element(
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}tvName" and @text="Notifications"]'
            f'/ancestor::*[@resource-id="{APP_ID}vgMenuItem"][1]//*[@resource-id="{APP_ID}tvDescription"]',
        ).text

    def set_notifications(self, on):
        """Open Notifications, set the switch, come back to Chat Settings."""
        self.click_when_settled(self._row("Notifications"))
        is_on = lambda d: d.find_element(*self.NOTIFICATIONS_SWITCH).get_attribute("checked") == "true"
        self.wait_until_settled(self.NOTIFICATIONS_SWITCH)  # page slides in
        for _ in range(2):  # tap again if the first tap was ignored
            if is_on(self.driver) == on:
                break
            self.click(self.NOTIFICATIONS_SWITCH)
            try:
                WebDriverWait(self.driver, 6).until(lambda d: is_on(d) == on)
            except TimeoutException:
                continue
        assert is_on(self.driver) == on, "Notifications switch did not change"
        self.click(self.BACK)
        expected = "On" if on else "Off"
        WebDriverWait(self.driver, 15).until(
            lambda _: self.notifications_state() == expected,
            f"Notifications row does not show {expected}",
        )

    # ---------- Favourites ----------

    def favourite_row_text(self):
        """"Remove from Favourites" when the person is a favourite,
        otherwise the add option."""
        return next(n for n in self.row_names() if "avourite" in n)

    def is_favourite(self):
        return self.favourite_row_text().lower().startswith("remove")

    def toggle_favourite(self):
        was = self.is_favourite()
        self.click_when_settled(self._row(self.favourite_row_text()))
        WebDriverWait(self.driver, 15).until(
            lambda _: self.is_favourite() != was, "Favourites option did not change"
        )

    # ---------- Block ----------

    def block(self):
        """Block -> pick the mildest reason -> Submit."""
        self.click_when_settled(self._row("Block"))
        assert self.wait_visible(self.FORM_TITLE).text == "Block User?", "Block form did not open"
        self.wait_until_settled(self.FORM_SUBMIT)  # the form slides up
        assert self.tick_reason(self.BLOCK_REASON), "Block reason could not be ticked"
        self.click_when_settled(self.FORM_SUBMIT)
        WebDriverWait(self.driver, 15).until(
            lambda d: not d.find_elements(*self.FORM_SUBMIT), "Block form did not close"
        )
        if self.is_visible_within(self.FORM_CLOSE, 5):  # "blocked" message
            self.click(self.FORM_CLOSE)

    # ---------- Report & Block ----------

    def open_report_form(self):
        self.click_when_settled(self._row("Report & Block"))
        title = self.wait_visible(self.FORM_TITLE).text
        self.wait_until_settled(self.FORM_SUBMIT)  # the form slides up
        return title

    def report_reasons(self):
        return [e.text for e in self.driver.find_elements(*self.FORM_REASON)]

    def tick_reason(self, text, ticked=True):
        """Tick (or untick) a reason. Returns whether it is ticked afterwards."""
        locator = self._reason(text)
        is_ticked = lambda d: d.find_element(*locator).get_attribute("checked") == "true"
        for _ in range(2):  # tap again if the first tap was ignored
            if is_ticked(self.driver) == ticked:
                break
            self.click_when_settled(locator)
            try:
                WebDriverWait(self.driver, 5).until(lambda d: is_ticked(d) == ticked)
            except TimeoutException:
                continue
        return is_ticked(self.driver)

    def close_form(self):
        self.click(self.FORM_CLOSE)
        WebDriverWait(self.driver, 10).until(
            lambda d: not d.find_elements(*self.FORM_SUBMIT), "Form did not close"
        )

    def submit_report(self):
        """Only used when POLO_SUBMIT_REPORTS=1."""
        assert self.tick_reason(self.REPORT_REASON), "Report reason could not be ticked"
        self.click_when_settled(self.FORM_SUBMIT)
        WebDriverWait(self.driver, 15).until(
            lambda d: not d.find_elements(*self.FORM_SUBMIT), "Report form did not close"
        )
        if self.is_visible_within(self.FORM_CLOSE, 5):
            self.click(self.FORM_CLOSE)
