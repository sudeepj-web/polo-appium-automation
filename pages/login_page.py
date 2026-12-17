from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage


class LoginPage(BasePage):

    # Locators
    MOBILE_NUMBER = (AppiumBy.ID, "com.polo.dating:id/loginPhoneET")
    EDIT_NUMBER_BUTTON = (AppiumBy.ID, "com.polo.dating:id/editNumberTV")
    GET_OTP_BUTTON = (AppiumBy.ID, "com.polo.dating:id/getOtpBTN")
    OTP_INPUT = (AppiumBy.ID, "com.polo.dating:id/otpEditText")
    RESEND_OTP_BUTTON = (AppiumBy.ID, "com.polo.dating:id/resendTV")
    AGE_CHECKBOX = (AppiumBy.ID, "com.polo.dating:id/ageCheckBox")
    DASHBOARD_ELEMENT = (AppiumBy.ID, "com.polo.dating:id/cardContainer")
    BOTTOM_NAV = (AppiumBy.ID, "com.polo.dating:id/bottomNavigationView")
    GOOGLE_CANCEL_BUTTON = (AppiumBy.ID, "com.google.android.gms:id/cancel")
    # A toast, or an inline error text on the login screens
    ERROR_TEXT = (
        AppiumBy.XPATH,
        '//android.widget.Toast'
        ' | //*[starts-with(@resource-id, "com.polo.dating:id/") and contains(@resource-id, "rror")]',
    )

    # ---------- App start ----------

    def wait_for_app_start(self, timeout=30):
        """Wait until the app shows a known first screen, closing Google's
        "Choose a phone number" sheet if that is what appears."""
        start_screens = (
            self.GOOGLE_CANCEL_BUTTON,
            self.MOBILE_NUMBER,
            self.EDIT_NUMBER_BUTTON,
            self.BOTTOM_NAV,
        )
        WebDriverWait(self.driver, timeout).until(
            lambda d: any(d.find_elements(*loc) for loc in start_screens),
            "App did not reach the login screen or dashboard",
        )
        self.dismiss_google_sheet_if_present()

    def dismiss_google_sheet_if_present(self, timeout=2):
        """Close Google's "Choose a phone number" sheet without picking a number.

        Uses the Back key instead of tapping the X: the sheet slides up from
        the bottom, so a tap on the X during the animation lands on the
        phone-number row and pre-fills the field with the emulator's number.
        """
        if self.is_visible_within(self.GOOGLE_CANCEL_BUTTON, timeout):
            self.driver.back()
            self.wait.until(
                lambda d: not d.find_elements(*self.GOOGLE_CANCEL_BUTTON),
                "Google phone-number sheet did not close",
            )

    # ---------- State checks ----------

    def is_dashboard_loaded(self):
        return self.is_present(self.BOTTOM_NAV) or self.is_present(self.DASHBOARD_ELEMENT)

    def verify_dashboard_loaded(self):
        self.wait_visible(self.BOTTOM_NAV)
        return True

    def is_mobile_number_screen_loaded(self):
        return self.is_present(self.MOBILE_NUMBER)

    def is_otp_screen_shown_within(self, timeout):
        return self.is_visible_within(self.OTP_INPUT, timeout)

    def is_dashboard_shown_within(self, timeout):
        return self.is_visible_within(self.BOTTOM_NAV, timeout)

    def mobile_number_text(self):
        """Digits currently in the phone number field ("" when only the hint shows)."""
        field = self.wait_visible(self.MOBILE_NUMBER)
        return "".join(ch for ch in (field.text or "") if ch.isdigit())

    def is_continue_enabled(self):
        return self.wait_visible(self.GET_OTP_BUTTON).is_enabled()

    def error_message(self, timeout=4):
        """Text of a toast or inline error shown after an action, or "".

        Used for the report only: the tests check what the app does (no OTP
        screen, no login), not the exact wording of the message.
        """
        try:
            element = WebDriverWait(self.driver, timeout, poll_frequency=0.3).until(
                lambda d: (d.find_elements(*self.ERROR_TEXT) or [False])[0]
            )
            return element.text or ""
        except TimeoutException:
            return ""

    # ---------- Actions ----------

    def open_mobile_number_screen(self):
        """Get to the phone-number field, going back from the OTP step if needed."""
        self.wait.until(
            lambda d: d.find_elements(*self.MOBILE_NUMBER)
            or d.find_elements(*self.EDIT_NUMBER_BUTTON)
        )
        if not self.is_present(self.MOBILE_NUMBER):
            self.click_edit_number()
        self.wait_visible(self.MOBILE_NUMBER)

    def enter_mobile_number(self, mobile_number):
        self.type_text(self.MOBILE_NUMBER, mobile_number)

    def click_continue(self):
        self.click(self.GET_OTP_BUTTON)

    def tap_continue_if_enabled(self):
        """Tap Continue if the app allows it. Returns whether it was tapped
        (a disabled button is also a valid way to reject bad input)."""
        button = self.wait_visible(self.GET_OTP_BUTTON)
        if not button.is_enabled():
            return False
        button.click()
        return True

    def enter_otp(self, otp):
        # The app submits automatically once all digits are entered.
        field = self.wait_visible(self.OTP_INPUT)
        field.click()
        field.send_keys(otp)

    def clear_otp(self):
        self.wait_visible(self.OTP_INPUT).clear()

    def click_edit_number(self):
        self.click(self.EDIT_NUMBER_BUTTON)

    def click_resend_otp(self, timeout=90):
        """Wait out any resend countdown, then tap RESEND OTP."""

        def resend_ready(driver):
            buttons = driver.find_elements(*self.RESEND_OTP_BUTTON)
            if not buttons:
                return False
            button = buttons[0]
            ready = (
                button.is_enabled()
                and "RESEND" in button.text.upper()
                and not any(ch.isdigit() for ch in button.text)
            )
            return button if ready else False

        WebDriverWait(self.driver, timeout).until(
            resend_ready, "RESEND OTP never became available"
        ).click()

    def set_age_checkbox(self, checked):
        """Put the age checkbox in the given state (instead of blindly toggling)."""
        checkbox = self.wait_visible(self.AGE_CHECKBOX)
        if (checkbox.get_attribute("checked") == "true") != checked:
            checkbox.click()

    # ---------- Flows ----------

    def login(self, mobile_number, otp):
        self.open_mobile_number_screen()
        self.set_age_checkbox(True)
        self.enter_mobile_number(mobile_number)
        self.click_continue()
        self.enter_otp(otp)
        self.verify_dashboard_loaded()

    def ensure_logged_in(self, mobile_number, otp):
        if self.is_dashboard_loaded():
            return
        try:
            self.login(mobile_number, otp)
        except TimeoutException as exc:
            raise AssertionError(
                "Could not log in before the test: dashboard did not load"
            ) from exc
