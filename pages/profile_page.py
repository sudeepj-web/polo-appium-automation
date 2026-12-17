import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage

APP_ID = "com.polo.dating:id/"
CHROME = "com.android.chrome"


class ProfilePage(BasePage):
    """Profile tab ("My Profile") and the Edit Profile screen."""

    # ---------- Locators ----------

    PROFILE_TAB = (AppiumBy.ID, APP_ID + "nav_profile")
    TOOLBAR_TITLE = (AppiumBy.ID, APP_ID + "toolbarTitle")  # "My Profile" / "Edit Profile" / "Settings"
    MENU_BUTTON = (AppiumBy.ID, APP_ID + "menu_overflow")    # three dots, top right
    MENU_SETTINGS = (AppiumBy.XPATH, f'//*[@resource-id="{APP_ID}title"]/ancestor::*[@clickable="true"][1]')
    EDIT_DETAILS_BUTTON = (AppiumBy.ID, APP_ID + "editBtn")

    # Values shown on My Profile
    NAME = (AppiumBy.ID, APP_ID + "nameTV")
    CITY = (AppiumBy.ID, APP_ID + "locationTV")
    AGE = (AppiumBy.ID, APP_ID + "ageTV")
    POSITION = (AppiumBy.ID, APP_ID + "positionTV")
    PLACE = (AppiumBy.ID, APP_ID + "placeTV")

    # Edit Profile
    EDIT_NICKNAME = (AppiumBy.ID, APP_ID + "nameET")
    EDIT_DAY = (AppiumBy.ID, APP_ID + "dayET")
    EDIT_MONTH = (AppiumBy.ID, APP_ID + "monthET")
    EDIT_YEAR = (AppiumBy.ID, APP_ID + "yearET")
    EDIT_POSITION = (AppiumBy.ID, APP_ID + "positionET")
    EDIT_PLACE_YES = (AppiumBy.ID, APP_ID + "toggleYes")
    EDIT_PLACE_NO = (AppiumBy.ID, APP_ID + "toggleNo")
    EDIT_BIO = (AppiumBy.ID, APP_ID + "bioET")
    EDIT_SAVE = (AppiumBy.ID, APP_ID + "saveBtn")

    # Position opens a picker sheet instead of a keyboard
    POSITION_PICKER_OPTION = (AppiumBy.XPATH, '//*[@text="Vers Bottom"]')

    # Text fields: tapping them gives keyboard focus
    EDITABLE_FIELDS = {
        "Nickname": EDIT_NICKNAME,
        "Day of birth": EDIT_DAY,
        "Month of birth": EDIT_MONTH,
        "Year of birth": EDIT_YEAR,
        "Bio": EDIT_BIO,
    }

    # ---------- Profile tab ----------

    def open(self):
        """Tap Profile in the bottom bar (again if the first tap was ignored,
        e.g. right after a dialog closed)."""
        for attempt in range(2):
            self.click_when_settled(self.PROFILE_TAB)
            try:
                self.wait_for_title("My Profile", timeout=10)
                return
            except TimeoutException:
                if attempt == 1:
                    raise

    def title(self):
        return self.wait_visible(self.TOOLBAR_TITLE).text

    def wait_for_title(self, title, timeout=20):
        WebDriverWait(self.driver, timeout).until(
            lambda d: any(e.text == title for e in d.find_elements(*self.TOOLBAR_TITLE)),
            f'"{title}" screen did not open',
        )

    def shown_details(self):
        """The details shown on My Profile, e.g. {"name": "TestSDK7", ...}."""
        return {
            "name": self.wait_visible(self.NAME).text,
            "city": self.driver.find_element(*self.CITY).text,
            "age": self.driver.find_element(*self.AGE).text,
            "position": self.driver.find_element(*self.POSITION).text,
            "place": self.driver.find_element(*self.PLACE).text,
        }

    def open_settings(self):
        """Three dots (top right) -> Settings."""
        self.click(self.MENU_BUTTON)
        self.click_when_settled(self.MENU_SETTINGS)
        self.wait_visible(SettingsPage.LOGOUT)

    # ---------- Edit Profile ----------

    def open_edit_details(self):
        self.click(self.EDIT_DETAILS_BUTTON)
        self.wait_for_title("Edit Profile")
        self.wait_visible(self.EDIT_NICKNAME)

    def field_is_editable(self, locator):
        """Enabled, tappable and takes keyboard focus when tapped."""
        element = self.wait_visible(locator)
        if element.get_attribute("enabled") != "true" or element.get_attribute("clickable") != "true":
            return False
        element.click()
        time.sleep(0.5)
        focused = self.driver.find_element(*locator).get_attribute("focused") == "true"
        if self.driver.is_keyboard_shown():
            self.driver.hide_keyboard()
        return focused

    def position_picker_opens(self):
        """Tap Position: the picker sheet opens. Closed with Back, so the
        position is not changed."""
        self.click(self.EDIT_POSITION)
        opened = self.is_visible_within(self.POSITION_PICKER_OPTION, 8)
        if opened:
            self.driver.back()
            WebDriverWait(self.driver, 10).until(
                lambda d: not d.find_elements(*self.POSITION_PICKER_OPTION),
                "Position picker did not close",
            )
        return opened

    def place_answer(self):
        """"YES" or "NO", whichever toggle is on."""
        yes = self.driver.find_element(*self.EDIT_PLACE_YES)
        return "YES" if yes.get_attribute("checked") == "true" else "NO"

    def tap_place(self, answer):
        self.click(self.EDIT_PLACE_YES if answer == "YES" else self.EDIT_PLACE_NO)
        time.sleep(0.5)

    def field_values(self):
        values = {name: self.field_text(loc) for name, loc in self.EDITABLE_FIELDS.items()}
        values["Position"] = self.driver.find_element(*self.EDIT_POSITION).text
        values["Place to meet"] = self.place_answer()
        return values

    def field_text(self, locator):
        """A text field's value, "" when it is empty (Android reports the
        hint as the text of an empty field)."""
        element = self.driver.find_element(*locator)
        text = element.text or ""
        try:
            hint = element.get_attribute("hint")
        except Exception:
            hint = None
        return "" if hint and text == hint else text

    def set_field(self, locator, text):
        """Replace a text field's value and close the keyboard."""
        self.type_text(locator, text)
        if self.driver.is_keyboard_shown():
            self.driver.hide_keyboard()

    def restart_app(self):
        """Restart the app (still logged in) and wait for the bottom bar."""
        self.driver.terminate_app("com.polo.dating")
        self.driver.activate_app("com.polo.dating")
        self.wait_visible(self.PROFILE_TAB, 30)

    def reopen_edit_details(self):
        """Restart the app, then Profile -> Edit Details (values come fresh
        from the server, not from the screen that was just edited)."""
        self.restart_app()
        self.open()
        self.open_edit_details()

    def save(self):
        """Tap Save (scrolling it into view if needed)."""
        if not self.is_present(self.EDIT_SAVE):
            self.driver.find_element(
                AppiumBy.ANDROID_UIAUTOMATOR,
                'new UiScrollable(new UiSelector().scrollable(true))'
                f'.scrollIntoView(new UiSelector().resourceId("{APP_ID}saveBtn"))',
            )
        self.click(self.EDIT_SAVE)


class SettingsPage(BasePage):
    """Settings (Profile -> three dots -> Settings)."""

    # ---------- Locators ----------

    LANGUAGE_BUTTON = (AppiumBy.ID, APP_ID + "languageIcon")  # top right
    PREMIUM_SETTINGS = (AppiumBy.ID, APP_ID + "premiumSettingsBTN")
    PRIVACY_POLICY = (AppiumBy.ID, APP_ID + "privacyPolicyTV")
    TERMS = (AppiumBy.ID, APP_ID + "tncTV")
    INVOICE = (AppiumBy.ID, APP_ID + "invoicesTV")
    CHILD_SAFETY = (AppiumBy.ID, APP_ID + "childSafetyTV")
    CONTACT_US = (AppiumBy.ID, APP_ID + "contactUsTV")
    BLOCKED_USERS = (AppiumBy.ID, APP_ID + "blockedUsersTV")
    DEACTIVATE = (AppiumBy.ID, APP_ID + "deactivateAccountTV")
    HIDE_APP = (AppiumBy.ID, APP_ID + "hideAppTV")
    LOGOUT = (AppiumBy.ID, APP_ID + "logoutTV")

    # Premium Settings page
    PAGE_HEADER = (AppiumBy.ID, APP_ID + "tvHeaderTitle")  # "Premium Settings" / "Contact Us"
    PAGE_BACK = (AppiumBy.ID, APP_ID + "ivBack")
    PREMIUM_MEMBER_SINCE = (AppiumBy.ID, APP_ID + "tvPremiumMemberSince")

    # Invoice sheet
    INVOICE_RECEIPT_ID = (AppiumBy.ID, APP_ID + "tvReceiptId")
    INVOICE_STATE = (AppiumBy.ID, APP_ID + "tvState")
    INVOICE_VIEW = (AppiumBy.ID, APP_ID + "btnView")

    # Contact Us form
    CONTACT_TITLE_FIELD = (AppiumBy.ID, APP_ID + "titleET")
    CONTACT_DETAILS_FIELD = (AppiumBy.ID, APP_ID + "reviewET")
    CONTACT_SUBMIT = (AppiumBy.ID, APP_ID + "submitBtn")

    # Blocked Users page
    BLOCKED_NAME = (AppiumBy.ID, APP_ID + "channelName")
    BLOCKED_EMPTY = (AppiumBy.ID, APP_ID + "emptyTV")

    # Deactivate sheet
    DEACTIVATE_TITLE = (AppiumBy.ID, APP_ID + "deactivateTitle")
    DEACTIVATE_CONFIRM = (AppiumBy.ID, APP_ID + "deactivateConfirmBTN")  # never tapped
    DEACTIVATE_CANCEL = (AppiumBy.ID, APP_ID + "deactivateCancelBTN")

    # Hide app dialog (also used from the home page menu)
    HIDE_TITLE = (AppiumBy.ID, APP_ID + "confirmationTitle")
    HIDE_NO = (AppiumBy.ID, APP_ID + "noBTN")
    HIDE_YES = (AppiumBy.ID, APP_ID + "yesBTN")  # never tapped

    # Logout dialog
    LOGOUT_TITLE = (AppiumBy.ID, APP_ID + "logoutTitle")
    LOGOUT_CONFIRM = (AppiumBy.ID, APP_ID + "logOutBtn")
    LOGOUT_CANCEL = (AppiumBy.ID, APP_ID + "cancelBtn")

    # Language sheet
    LANGUAGE_ENGLISH = (AppiumBy.XPATH, f'//*[@resource-id="{APP_ID}subTv" and @text="English"]/ancestor::*[@clickable="true"][1]')
    LANGUAGE_HINDI = (AppiumBy.XPATH, f'//*[@resource-id="{APP_ID}subTv" and @text="हिन्दी"]/ancestor::*[@clickable="true"][1]')

    # Chrome (policies open in the browser)
    CHROME_URL = (AppiumBy.ID, f"{CHROME}:id/url_bar")
    CHROME_NO_THANKS = (AppiumBy.ID, f"{CHROME}:id/negative_button")  # Chrome's own notification prompt

    # Labels that change with the language
    LABELS = {
        "English": {"Hide my app": HIDE_APP, "Deactivate Account": DEACTIVATE},
        "Hindi": {"App Hide Karein": HIDE_APP, "Account band kare": DEACTIVATE},
    }

    # ---------- Helpers ----------

    def is_shown(self, timeout=10):
        return self.is_visible_within(self.LOGOUT, timeout)

    def tap_item(self, locator):
        """Tap a settings row, scrolling it into view if needed."""
        if not self.is_present(locator):
            self.driver.find_element(
                AppiumBy.ANDROID_UIAUTOMATOR,
                'new UiScrollable(new UiSelector().scrollable(true))'
                f'.scrollIntoView(new UiSelector().resourceId("{locator[1]}"))',
            )
        self.click_when_settled(locator)

    def back_to_settings(self):
        """Go back until Settings shows again (from a page, sheet or Chrome)."""
        for _ in range(4):
            if self.is_shown(timeout=2):
                return
            if self.driver.current_package != "com.polo.dating":
                self.driver.activate_app("com.polo.dating")
            else:
                self.driver.back()
        assert self.is_shown(), "Could not get back to Settings"

    # ---------- Pages that open in Chrome ----------

    def open_in_browser(self, locator, timeout=30):
        """Tap a settings row that opens a web page. Returns the page URL."""
        self.tap_item(locator)
        WebDriverWait(self.driver, timeout).until(
            lambda d: d.current_package == CHROME, "Browser did not open"
        )
        if self.is_visible_within(self.CHROME_NO_THANKS, 3):
            self.click(self.CHROME_NO_THANKS)  # Chrome's notification prompt
        return self.wait_visible(self.CHROME_URL, timeout).text

    def page_text_visible(self, text, timeout=20):
        return self.is_visible_within(
            (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{text}")'), timeout
        )

    # ---------- Language ----------

    def change_language(self, language):
        """Language icon -> English / Hindi. The app restarts on the home
        page; this opens Settings again afterwards."""
        self.click(self.LANGUAGE_BUTTON)
        self.click_when_settled(self.LANGUAGE_HINDI if language == "Hindi" else self.LANGUAGE_ENGLISH)
        profile = ProfilePage(self.driver)
        self.wait_visible(profile.PROFILE_TAB, 30)
        profile.open()
        profile.open_settings()

    def label_texts(self):
        return {
            "hide": self.driver.find_element(*self.HIDE_APP).text,
            "deactivate": self.driver.find_element(*self.DEACTIVATE).text,
        }

    def wait_for_labels(self, language, timeout=15):
        expected = list(self.LABELS[language])
        WebDriverWait(self.driver, timeout).until(
            lambda d: [d.find_element(*self.HIDE_APP).text,
                       d.find_element(*self.DEACTIVATE).text] == expected,
            f"Settings labels are not in {language}: {self.label_texts()}",
        )

    # ---------- Blocked users ----------

    def blocked_names(self):
        return [e.text for e in self.driver.find_elements(*self.BLOCKED_NAME)]

    def unblock(self, name):
        """Tap Unblock on the row for `name` (unblocking is immediate)."""
        button = (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}channelName" and starts-with(@text, "{name}")]'
            f'/ancestor::*[@resource-id="{APP_ID}parentView"][1]//*[@resource-id="{APP_ID}unblockBTN"]',
        )
        self.click(button)
        WebDriverWait(self.driver, 15, ignored_exceptions=[StaleElementReferenceException]).until(
            lambda d: not any(n.startswith(name) for n in self.blocked_names()),
            f'"{name}" is still in Blocked Users after Unblock',
        )
