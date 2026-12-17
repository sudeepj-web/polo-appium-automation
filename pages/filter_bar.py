import re
import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.common.actions import interaction
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.pointer_input import PointerInput

from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage

APP_ID = "com.polo.dating:id/"


class Filter:
    """One filter chip and the ids of its parts."""

    def __init__(self, name, chip_id, title_id):
        self.name = name
        self.chip = (AppiumBy.ID, APP_ID + chip_id)
        # The saved value shows as an extra label in the chip, next to its
        # title (e.g. "Position  Top"). It is any text in the chip that isn't
        # the title, so no separate id is needed for it.
        self.value = (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}{chip_id}"]'
            f'/android.widget.TextView[not(@resource-id="{APP_ID}{title_id}")]',
        )



class FilterBar(BasePage):
    """The five filter chips (Distance, Age, Online, Have Place, Position)
    and their bottom sheets. The inbox page and the home page both have them.

    POSITION_RESET_VALUE: what the Position chip shows after Reset.
    None means the chip is cleared (inbox); the home page instead resets
    Position to all five options."""

    POSITION_RESET_VALUE = None

    # Filter chips
    DISTANCE = Filter("Distance", "distanceFilterBtn", "distanceFilterTitle")
    AGE = Filter("Age", "ageFilterBtn", "ageFilterTitle")
    ONLINE = Filter("Online", "onlineStatusFilterBtn", "onlineStatusFilterTitle")
    HAVE_PLACE = Filter("Have Place", "withPlaceFilterBtn", "withPlaceFilterTitle")
    POSITION = Filter("Position", "positionFilterBtn", "positionFilterTitle")
    ALL_FILTERS = (DISTANCE, AGE, ONLINE, HAVE_PLACE, POSITION)

    # Filter sheet (opens from a chip)
    SHEET_RESET = (AppiumBy.ID, APP_ID + "resetBTN")
    SHEET_SAVE = (AppiumBy.ID, APP_ID + "saveBTN")
    DISTANCE_SLIDER = (AppiumBy.ID, APP_ID + "customDistanceSlider")
    AGE_SLIDER = (AppiumBy.ID, APP_ID + "customMinMaxSlider")

    @staticmethod
    def _option(label_id, text):
        """A tile in a filter sheet (Yes/No, Top/Bottom...). The label is not
        clickable; its parent tile is."""
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}{label_id}" and @text="{text}"]'
            '/ancestor::*[@clickable="true"][1]',
        )

    ONLINE_OPTIONS = ("Yes", "No")
    HAVE_PLACE_OPTIONS = ("Yes", "No")
    POSITION_OPTIONS = ("Top", "Vers Top", "Bottom", "Vers Bottom", "Versatile")

    # Slider ranges and where their tracks are drawn inside the slider view
    # (fractions of the view's width), measured from the app's screens.
    DISTANCE_KM_RANGE = (0.5, 20.0)
    DISTANCE_TRACK = (0.072, 0.928)
    AGE_RANGE = (18, 80)
    AGE_TRACK = (0.038, 0.962)


    # ---------- Reading chips ----------

    def chip_value(self, flt):
        """The value shown on a filter chip, or None when nothing is applied."""
        values = self.driver.find_elements(*flt.value)
        return values[0].text if values else None

    def wait_for_chip_value(self, flt, expected=None, timeout=10):
        """Wait for the chip to show a value (or exactly `expected`)."""
        def shown(_):
            value = self.chip_value(flt)
            if value is None:
                return False
            return value if expected is None or value == expected else False
        return WebDriverWait(self.driver, timeout).until(
            shown, f"{flt.name} chip did not show {expected or 'a value'}"
        )

    def wait_for_chip_cleared(self, flt, timeout=10):
        WebDriverWait(self.driver, timeout).until(
            lambda _: self.chip_value(flt) is None,
            f"{flt.name} chip still shows a value after reset",
        )

    def open_filter(self, flt):
        """Tap a chip and wait for its sheet to finish sliding up."""
        self.click(flt.chip)
        self.wait_until_settled(self.SHEET_RESET)

    def reset_filter(self, flt):
        """Open the filter and tap Reset (the sheet closes by itself)."""
        self.open_filter(flt)
        self.click_when_settled(self.SHEET_RESET)
        self.wait.until(lambda d: not d.find_elements(*self.SHEET_RESET))

    def save_filter(self):
        self.click_when_settled(self.SHEET_SAVE)
        self.wait.until(lambda d: not d.find_elements(*self.SHEET_RESET))

    def pick_online(self, option):
        """Online: tapping Yes/No applies it and closes the sheet."""
        self.open_filter(self.ONLINE)
        self.click_when_settled(self._option("onlineStatusTV", option))
        self.wait.until(lambda d: not d.find_elements(*self.SHEET_RESET))

    def pick_have_place(self, option):
        """Have Place: tapping Yes/No applies it and closes the sheet."""
        self.open_filter(self.HAVE_PLACE)
        self.click_when_settled(self._option("placeNameTv", option))
        self.wait.until(lambda d: not d.find_elements(*self.SHEET_RESET))

    def pick_position(self, option):
        """Position: tap an option, then Save."""
        self.open_filter(self.POSITION)
        self.click_when_settled(self._option("positionTv", option))
        self.save_filter()

    def set_distance(self, km):
        """Drag the distance thumb from its current value to `km`, then Save."""
        current = self.chip_value(self.DISTANCE)
        current_km = self._parse_km(current) if current else 5.0  # app default
        self.open_filter(self.DISTANCE)
        self._drag_slider(self.DISTANCE_SLIDER, self.DISTANCE_TRACK,
                          self.DISTANCE_KM_RANGE, current_km, km)
        self.save_filter()

    def set_min_age(self, age):
        """Drag the lower age thumb from its current value to `age`, then Save."""
        current = self.chip_value(self.AGE)
        current_min = int(current.split("-")[0]) if current else self.AGE_RANGE[0]
        self.open_filter(self.AGE)
        self._drag_slider(self.AGE_SLIDER, self.AGE_TRACK,
                          self.AGE_RANGE, current_min, age)
        self.save_filter()

    @staticmethod
    def _parse_km(text):
        number = float(re.search(r"[\d.]+", text).group())
        return number / 1000 if text.strip().endswith(" m") else number

    def _drag_slider(self, slider, track, value_range, from_value, to_value):
        """Drag a slider thumb. The slider is drawn by the app (its values are
        not readable), so thumb positions are worked out from the value range."""
        rect = self.wait_until_settled(slider).rect
        left = rect["x"] + rect["width"] * track[0]
        right = rect["x"] + rect["width"] * track[1]
        low, high = value_range

        def x_for(value):
            return int(left + (value - low) / (high - low) * (right - left))

        y = int(rect["y"] + rect["height"] / 2)
        start, end = x_for(from_value), x_for(to_value)
        actions = ActionBuilder(
            self.driver, mouse=PointerInput(interaction.POINTER_TOUCH, "finger")
        )
        finger = actions.pointer_action
        finger.move_to_location(start, y).pointer_down().pause(0.2)
        for step in range(1, 6):  # move in steps so the slider follows
            finger.move_to_location(start + (end - start) * step // 5, y)
        finger.pause(0.2).release()
        actions.perform()
        time.sleep(0.5)

    # ---------- Position (multi-select) ----------

    def position_values(self):
        """The positions listed on the Position chip, as a set."""
        value = self.chip_value(self.POSITION)
        return {p.strip() for p in value.split(",")} if value else set()

    def wait_for_position_values(self, expected, timeout=10):
        WebDriverWait(self.driver, timeout).until(
            lambda _: self.position_values() == set(expected),
            f"Position chip did not show {sorted(expected)}",
        )

    def wait_for_filter_reset(self, flt, timeout=10):
        """After Reset: the chip is cleared, except Position on pages where
        Reset means "all positions"."""
        if flt is self.POSITION and self.POSITION_RESET_VALUE:
            self.wait_for_position_values(self.POSITION_RESET_VALUE, timeout)
        else:
            self.wait_for_chip_cleared(flt, timeout)
