import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.support.ui import WebDriverWait

# The home page redraws a lot (feed reloads after a city change, cards
# re-render), so an element found a moment ago can be gone when it is read.
# Waits on this page retry on those errors instead of failing.
REDRAW_ERRORS = (StaleElementReferenceException, NoSuchElementException)

from pages.filter_bar import APP_ID, FilterBar


class HomePage(FilterBar):
    """Home (Match) page: the travel / location bar at the top, the five
    filter chips (from FilterBar), and the feed of profile cards.

    On the home page, Reset on Position selects all five positions again
    (that is the home default), instead of clearing the chip.
    """

    POSITION_RESET_VALUE = FilterBar.POSITION_OPTIONS

    # ---------- Locators ----------

    # Location bar at the top of the home page
    LOCATION_BAR = (AppiumBy.ID, APP_ID + "locationSearchSection")
    LOCATION_LABEL = (AppiumBy.ID, APP_ID + "tvTravelLabel")  # "Your Current Location" / "Showing people in"
    LOCATION_CITY = (AppiumBy.ID, APP_ID + "tvTravelCity")    # "Bengaluru" / "Hyderabad"
    CHANGE_LOCATION = (AppiumBy.ID, APP_ID + "tvChangeCity")  # "Change"

    # Change location screen ("Meet people from other locations")
    CITY_FIELD = (AppiumBy.ID, APP_ID + "etCity")
    CITY_SUGGESTION_NAME = (AppiumBy.ID, APP_ID + "tvName")       # e.g. "Hyderabad, Telangana"
    SHOW_CITY_PROFILES = (AppiumBy.ID, APP_ID + "btnChangeCity")  # "Show Hyderabad profiles"
    SHOW_HOME_CITY_PROFILES = (AppiumBy.ID, APP_ID + "btnTurnOff")  # "Show Bengaluru profiles"
    LOCATION_SCREEN_BACK = (AppiumBy.ID, APP_ID + "btnBack")

    # Feed
    FEED = (AppiumBy.ID, APP_ID + "homeRecyclerView")
    FEED_CARD = (AppiumBy.ID, APP_ID + "cardContainer")
    CARD_NAME = (AppiumBy.ID, APP_ID + "nameTV")

    # Profile page (opens when a card is tapped)
    PROFILE_BODY = (AppiumBy.ID, APP_ID + "scrollContainer")
    PROFILE_NAME = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{APP_ID}scrollContainer"]//*[@resource-id="{APP_ID}nameTV"]',
    )
    PROFILE_MESSAGE_BUTTON = (AppiumBy.ID, APP_ID + "messageBtn")

    # Three-dot menu (top right of the home page) -> Hide App
    MENU_BUTTON = (AppiumBy.ID, APP_ID + "menuIcon")
    MENU_HIDE_APP = (AppiumBy.ID, APP_ID + "hideAppTV")
    HIDE_APP_QUESTION = (AppiumBy.ID, APP_ID + "confirmationTitle")  # "Do you want to hide polo app?"
    HIDE_APP_NO = (AppiumBy.ID, APP_ID + "noBTN")
    HIDE_APP_YES = (AppiumBy.ID, APP_ID + "yesBTN")  # never tapped by the tests

    # "Liking Polo App? Rate Us" sheet the app pops up now and then.
    # The tests only close it (X); they never submit a rating.
    RATING_PROMPT = (AppiumBy.ID, APP_ID + "userRatingBar")
    RATING_PROMPT_CLOSE = (AppiumBy.ID, APP_ID + "closeBtn")

    # Text shown in the location bar
    HOME_CITY_LABEL = "Your Current Location"
    OTHER_CITY_LABEL = "Showing people in"

    # ---------- Pop-ups ----------

    def close_rating_prompt(self):
        """Close the "Liking Polo App? Rate Us" sheet if it is showing.
        It covers the feed, hiding the cards. Closed with X, never rated."""
        if self.is_present(self.RATING_PROMPT):
            self.click(self.RATING_PROMPT_CLOSE)
            WebDriverWait(self.driver, 10).until(
                lambda d: not d.find_elements(*self.RATING_PROMPT),
                '"Rate Us" sheet did not close',
            )

    # ---------- Location bar ----------

    def wait_loaded(self):
        self.wait_visible(self.LOCATION_CITY)
        self.close_rating_prompt()
        self.wait_visible(self.FEED_CARD)

    def _wait(self, timeout, poll=0.5):
        """A wait that retries if the screen redraws mid-read."""
        return WebDriverWait(self.driver, timeout, poll_frequency=poll,
                             ignored_exceptions=REDRAW_ERRORS)

    def _read_text(self, locator, timeout=20):
        """Text of an element, re-reading it if the screen redraws."""
        return self._wait(timeout).until(
            lambda d: d.find_element(*locator).text, f"Could not read {locator[1]}"
        )

    def location_label(self):
        return self._read_text(self.LOCATION_LABEL)

    def location_city(self):
        return self._read_text(self.LOCATION_CITY)

    def wait_for_location(self, label, city, timeout=30):
        """Wait until the bar at the top reads `label` / `city`."""
        self._wait(timeout).until(
            lambda d: d.find_element(*self.LOCATION_CITY).text == city
            and d.find_element(*self.LOCATION_LABEL).text == label,
            f'Top of home page did not show "{label} {city}"',
        )

    def open_change_location(self):
        """Tap the location bar and wait for the change-location screen.

        A notification banner can drop down over the location bar; if the tap
        opened something else, go back and try again.
        """
        for _ in range(3):
            self.click_when_settled(self.LOCATION_BAR)
            if self.is_visible_within(self.SHOW_HOME_CITY_PROFILES, 8):
                return
            self.driver.back()
            self.is_visible_within(self.LOCATION_BAR, 10)
        raise AssertionError("Change location screen did not open")

    def choose_city(self, city):
        """Type a city, pick its suggestion and tap "Show <city> profiles"."""
        self.open_change_location()
        self.type_text(self.CITY_FIELD, city)
        suggestion = (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}tvName" and starts-with(@text, "{city}")]'
            '/ancestor::*[@clickable="true"][1]',
        )
        self.click_when_settled(suggestion)
        self._wait(15).until(
            lambda d: d.find_element(*self.SHOW_CITY_PROFILES).text.strip()
            == f"Show {city} profiles",
            f'Button did not change to "Show {city} profiles"',
        )
        self.click(self.SHOW_CITY_PROFILES)

    def show_home_city(self):
        """Open change location and tap "Show <home city> profiles".
        Returns the home city named on the button (e.g. "Bengaluru")."""
        self.open_change_location()
        label = self._read_text(self.SHOW_HOME_CITY_PROFILES)
        city = label.strip().removeprefix("Show ").removesuffix(" profiles")
        self.click(self.SHOW_HOME_CITY_PROFILES)
        return city

    def ensure_home_city(self, home_city="Bengaluru"):
        """Make sure the feed is for the home city (used for setup/cleanup)."""
        if self.location_label() != self.HOME_CITY_LABEL:
            self.show_home_city()
            self.wait_for_location(self.HOME_CITY_LABEL, home_city)

    # ---------- Feed ----------

    def feed_names(self):
        """Names on the feed cards currently on screen, top to bottom.
        Re-reads the list if the feed redraws while reading it. Closes the
        "Rate Us" sheet first, which can pop up after a scroll and hide the cards."""
        self.close_rating_prompt()
        # Wrapped in a tuple so an empty feed ([]) still counts as a result.
        return self._wait(10, poll=0.3).until(
            lambda d: ([e.text for e in d.find_elements(*self.CARD_NAME)],),
            "Could not read the feed",
        )[0]

    def wait_for_feed(self, different_from=None, timeout=30):
        """Wait until the feed has loaded and stopped changing, then return
        the card names. With `different_from`, also wait until the cards
        differ from that earlier list (i.e. the feed actually reloaded).

        "Stopped changing" = the same names on two reads 1.5s apart, so a
        list read halfway through a reload (old and new cards mixed) is
        never returned.
        """
        last = []

        def loaded(_):
            nonlocal last
            self.close_rating_prompt()
            names = self.feed_names()
            stable = bool(names) and names == last
            last = names
            if not stable:
                return False
            if different_from is not None and names[:2] == different_from[:2]:
                return False
            return names

        return self._wait(timeout, poll=1.5).until(loaded, "Feed did not load")

    def scroll_feed(self, direction):
        """Scroll the feed "down" or "up". Returns False at the end."""
        self.close_rating_prompt()
        feed = self.driver.find_element(*self.FEED)
        can_scroll_more = self.driver.execute_script("mobile: scrollGesture", {
            "elementId": feed.id,
            "direction": direction,
            "percent": 0.8,
        })
        time.sleep(1.5)
        return bool(can_scroll_more)

    def scroll_feed_to_top(self, max_scrolls=10):
        for _ in range(max_scrolls):
            if not self.scroll_feed("up"):
                break

    # ---------- Three-dot menu ----------

    def open_hide_app_question(self):
        """Three dots (top right) -> Hide App. Returns the question shown."""
        self.close_rating_prompt()
        self.click_when_settled(self.MENU_BUTTON)
        self.click_when_settled(self.MENU_HIDE_APP)
        return self.wait_visible(self.HIDE_APP_QUESTION).text

    def answer_hide_app_no(self):
        self.click(self.HIDE_APP_NO)
        WebDriverWait(self.driver, 10).until(
            lambda d: not d.find_elements(*self.HIDE_APP_QUESTION),
            "Hide app question did not close after No",
        )

    # ---------- Profile ----------

    def open_first_card(self):
        """Tap the first feed card. Returns the name shown on it."""
        self.close_rating_prompt()
        name = self.wait_visible(self.CARD_NAME).text
        self.click_when_settled(self.FEED_CARD)
        return name

    def profile_name(self, timeout=15):
        try:
            return self.wait_visible(self.PROFILE_NAME, timeout).text
        except TimeoutException:
            return None

    def is_profile_open(self):
        return self.is_present(self.PROFILE_BODY) and self.is_present(
            self.PROFILE_MESSAGE_BUTTON
        )
