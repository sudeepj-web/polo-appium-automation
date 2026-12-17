import re

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.support.ui import WebDriverWait

from pages.filter_bar import APP_ID, FilterBar

# New messages from other users re-sort and reload the inbox list, so a row
# found a moment ago can be gone. Waits here ignore that and look again.
LIST_MOVES = [StaleElementReferenceException, NoSuchElementException]


def _retry_if_list_moved(action, attempts=3):
    """Run `action`; if the inbox list re-rendered under it, try again."""
    for attempt in range(attempts):
        try:
            return action()
        except StaleElementReferenceException:
            if attempt == attempts - 1:
                raise


class InboxPage(FilterBar):
    """Inbox page: search, plus the five filter chips (from FilterBar).
    After Reset, every inbox chip is cleared, Position included."""

    # ---------- Locators ----------

    INBOX_TITLE = (AppiumBy.ID, APP_ID + "inboxTitleTV")

    # Search
    SEARCH_BUTTON = (AppiumBy.ID, APP_ID + "inboxSearchBtn")
    SEARCH_FIELD = (AppiumBy.ID, APP_ID + "inboxSearchEt")
    SEARCH_BACK_BUTTON = (AppiumBy.ID, APP_ID + "inboxSearchBackBtn")
    THREAD_TITLE = (AppiumBy.ID, APP_ID + "tvTitle")  # name on each chat row

    # ---------- Search ----------

    def is_inbox_shown(self, timeout=10):
        return self.is_visible_within(self.INBOX_TITLE, timeout)

    def search(self, text):
        self.click(self.SEARCH_BUTTON)
        self.type_text(self.SEARCH_FIELD, text)

    def wait_for_search_result(self, name_pattern, timeout=20):
        """Wait until a chat row whose name matches `name_pattern` is listed.
        Returns that row's full name."""
        def match(d):
            for row in d.find_elements(*self.THREAD_TITLE):
                if re.search(name_pattern, row.text, re.IGNORECASE):
                    return row.text
            return False
        return WebDriverWait(self.driver, timeout).until(match, f"No search result matching {name_pattern!r}")

    def close_search(self):
        self.click(self.SEARCH_BACK_BUTTON)

    def is_search_open(self):
        return self.is_present(self.SEARCH_FIELD)

    # ---------- Chat threads: multi-select ----------

    THREAD_LIST = (AppiumBy.ID, APP_ID + "recyclerView")
    FAVOURITE_NAMES = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{APP_ID}favouritesRV"]//*[@resource-id="{APP_ID}nameTV"]',
    )
    SELECTION_COUNT = (AppiumBy.ID, APP_ID + "selectionCountTV")
    SELECTION_CLOSE = (AppiumBy.ID, APP_ID + "selectionCloseBtn")
    SELECTION_FAVOURITE = (AppiumBy.ID, APP_ID + "selectionFavouriteBtn")
    SELECTION_MUTE = (AppiumBy.ID, APP_ID + "selectionMuteBtn")
    SELECTION_DELETE = (AppiumBy.ID, APP_ID + "selectionDeleteBtn")  # never tapped
    ROW_CHECKBOX = (AppiumBy.ID, APP_ID + "cbSelection")
    ROW_MUTED_ICON = (AppiumBy.ID, APP_ID + "ivPushEnabledIcon")

    @staticmethod
    def short_name(title):
        """"Bunny, Top" -> "Bunny" (how the Favourites strip shows names)."""
        return title.split(",")[0].strip()

    FAVOURITES_STRIP = (AppiumBy.ID, APP_ID + "favouritesRV")

    def favourite_names(self):
        return _retry_if_list_moved(self._read_favourite_names)

    def _read_favourite_names(self):
        """Every name in the Favourites strip. The strip scrolls sideways and
        shows only ~3 names at once, so it is scrolled to read them all, then
        scrolled back to the start."""
        strips = self.driver.find_elements(*self.FAVOURITES_STRIP)
        if not strips:
            return []
        strip = strips[0]
        names = []

        def read():
            new = [e.text for e in self.driver.find_elements(*self.FAVOURITE_NAMES) if e.text not in names]
            names.extend(new)
            return new

        read()
        for _ in range(10):
            more = self.driver.execute_script("mobile: scrollGesture", {
                "elementId": strip.id, "direction": "right", "percent": 0.8})
            if not read() and not more:
                break
        for _ in range(10):
            if not self.driver.execute_script("mobile: scrollGesture", {
                    "elementId": strip.id, "direction": "left", "percent": 1.0}):
                break
        return names

    def visible_thread_titles(self):
        return [e.text for e in self.driver.find_elements(*self.THREAD_TITLE)]

    def pick_ordinary_threads(self, count, never=()):
        """Pick `count` chats from the inbox list that are safe to play with:
        not in Favourites and not starting with any name in `never`.
        Chosen at run time, so the tests don't depend on particular users."""
        WebDriverWait(self.driver, 30).until(
            lambda d: d.find_elements(*self.THREAD_TITLE), "Inbox chats did not load"
        )
        excluded = {n.lower() for n in self.favourite_names()} | {n.lower() for n in never}
        picked = []
        for title in self.visible_thread_titles():
            name = self.short_name(title)
            if not name or title in picked:
                continue
            if any(name.lower().startswith(x) or x.startswith(name.lower()) for x in excluded):
                continue
            picked.append(title)
            if len(picked) == count:
                return picked
        raise AssertionError(f"Not enough ordinary chats in the inbox (found {picked})")

    def thread_row(self, title):
        """The inbox row for `title`, scrolled into view.

        The inbox reorders live as messages arrive, so the row may be above
        or below the screen: look on screen first, then scroll down to it,
        then from the top of the list.
        """
        row = (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}tvTitle" and @text="{title}"]'
            f'/ancestor::*[@resource-id="{APP_ID}root"][1]',
        )
        if self.is_present(row):
            return self.driver.find_element(*row)
        scrollable = f'new UiScrollable(new UiSelector().resourceId("{APP_ID}recyclerView"))'
        target = f'new UiSelector().resourceId("{APP_ID}tvTitle").text("{title}")'
        for prefix in ("", ".scrollToBeginning(10)"):
            try:
                if prefix:
                    self.driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, scrollable + prefix)
                self.driver.find_element(AppiumBy.ANDROID_UIAUTOMATOR, f"{scrollable}.scrollIntoView({target})")
                break
            except NoSuchElementException:
                continue
        return self.wait.until(
            lambda d: d.find_element(*row), f'Chat "{title}" not found in the inbox'
        )

    def selection_count(self):
        elements = self.driver.find_elements(*self.SELECTION_COUNT)
        return int(elements[0].text) if elements else 0

    def select_threads(self, titles):
        """Long-press the first chat, then tap the others to add them."""
        _retry_if_list_moved(lambda: self.driver.execute_script(
            "mobile: longClickGesture",
            {"elementId": self.thread_row(titles[0]).id, "duration": 1200},
        ))
        self.wait_until_settled(self.SELECTION_COUNT)
        for title in titles[1:]:
            # A tap right after the long-press can be ignored: check the
            # row's tick and tap once more if needed.
            for _ in range(2):
                if self.is_selected(title):
                    break
                _retry_if_list_moved(lambda: self.thread_row(title).click())
                try:
                    WebDriverWait(self.driver, 4, ignored_exceptions=LIST_MOVES).until(
                        lambda _: self.is_selected(title))
                except TimeoutException:
                    continue
        WebDriverWait(self.driver, 10, ignored_exceptions=LIST_MOVES).until(
            lambda _: self.selection_count() == len(titles),
            f"Selection count is {self.selection_count()}, expected {len(titles)}",
        )

    def is_selected(self, title):
        def read():
            box = self.thread_row(title).find_element(*self.ROW_CHECKBOX)
            return box.get_attribute("checked") == "true"
        return _retry_if_list_moved(read)

    def _tap_selection_action(self, locator):
        self.click(locator)
        WebDriverWait(self.driver, 15).until(
            lambda d: not d.find_elements(*self.SELECTION_COUNT),
            "Selection mode did not close after the action",
        )

    def favourite_selected(self):
        """Favourites button: adds the selected chats, or removes them if
        they are already favourites (it toggles)."""
        self._tap_selection_action(self.SELECTION_FAVOURITE)

    def mute_selected(self):
        """Mute button: mutes the selected chats, or unmutes them (toggles)."""
        self._tap_selection_action(self.SELECTION_MUTE)

    def wait_for_favourites(self, include=(), exclude=(), timeout=30):
        def ok(_):
            names = self.favourite_names()
            return all(n in names for n in include) and not any(n in names for n in exclude)
        WebDriverWait(self.driver, timeout, poll_frequency=1, ignored_exceptions=LIST_MOVES).until(
            ok, f"Favourites are {self.favourite_names()}; expected {list(include)} in, {list(exclude)} out"
        )

    def is_muted(self, title):
        return _retry_if_list_moved(
            lambda: bool(self.thread_row(title).find_elements(*self.ROW_MUTED_ICON))
        )

    def wait_for_muted(self, titles, muted=True, timeout=30):
        """Wait until every chat in `titles` shows (or no longer shows) the
        muted icon."""
        WebDriverWait(self.driver, timeout, poll_frequency=1, ignored_exceptions=LIST_MOVES).until(
            lambda _: all(self.is_muted(t) == muted for t in titles),
            f"Chats {titles} did not become {'muted' if muted else 'unmuted'}",
        )

    def open_thread(self, title):
        _retry_if_list_moved(lambda: self.thread_row(title).click())
