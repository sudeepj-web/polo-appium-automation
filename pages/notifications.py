"""Phone notifications that pop up during a run (e.g. other users messaging
the test account) and get in the way of the tests.

Two layers:
1. conftest.py turns Android's pop-down notification banners ("heads-up"
   notifications) off on the device for the whole run, and back on at the
   end (utils/device.py). Messages still arrive; they just don't drop over
   the top of the screen, where they used to catch taps meant for the app.
2. As a backup, `install()` makes every wait in the suite (every
   WebDriverWait) check for a banner or an open notification shade once it
   has been failing for a couple of seconds, swipe it away, and carry on.
   Waits that succeed straight away pay nothing for this.
"""
import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

# Notification views drawn by Android's system UI (banner, shade, rows).
SYSTEM_NOTIFICATION = (
    AppiumBy.ANDROID_UIAUTOMATOR,
    'new UiSelector().packageName("com.android.systemui")'
    '.resourceIdMatches(".*(notification|heads_?up|expanded).*")',
)

# Start checking once a wait has been failing this long, then at most this often.
CHECK_EVERY_SECONDS = 2

# The status bar at the very top also belongs to the system UI; ignore
# anything that ends within this top share of the screen.
STATUS_BAR_SHARE = 0.06


def _notification_rects(driver):
    """Bounds of system notification views on screen. The app's own window
    is all Appium normally sees, so the other windows are switched on just
    for this lookup."""
    previous = driver.get_settings().get("enableMultiWindows", False)
    driver.update_settings({"enableMultiWindows": True})
    try:
        return [e.rect for e in driver.find_elements(*SYSTEM_NOTIFICATION)]
    finally:
        driver.update_settings({"enableMultiWindows": previous})


def dismiss_notification(driver):
    """If a notification banner or the notification shade covers the app,
    get rid of it. Returns True if something was dismissed. Never raises."""
    try:
        screen = driver.get_window_size()
        rects = [
            r for r in _notification_rects(driver)
            if r["width"] > 0 and r["height"] > 0
            and r["y"] + r["height"] > screen["height"] * STATUS_BAR_SHARE
        ]
        if not rects:
            return False
        biggest = max(rects, key=lambda r: r["height"])
        if biggest["height"] > screen["height"] / 2:
            driver.back()  # the notification shade is pulled down: close it
            what = "notification shade"
        else:
            x = biggest["x"] + biggest["width"] // 2
            y = biggest["y"] + biggest["height"] // 2
            driver.swipe(x, y, x, 1, 250)  # swipe the banner up and away
            what = "notification banner"
        print(f"\n[notifications] Dismissed a {what}; continuing")
        return True
    except Exception as exc:  # never break a test because of this check
        print(f"\n[notifications] Could not check for notifications: {exc}")
        return False


_original_until = WebDriverWait.until


def _until_dismissing_notifications(self, method, message=""):
    target = self._driver
    driver = target.parent if isinstance(target, WebElement) else target
    last_check = [time.monotonic()]

    def maybe_dismiss():
        now = time.monotonic()
        if now - last_check[0] >= CHECK_EVERY_SECONDS:
            last_check[0] = now
            dismiss_notification(driver)

    def check(d):
        try:
            result = method(d)
        except Exception:
            maybe_dismiss()
            raise
        if not result:
            maybe_dismiss()
        return result

    return _original_until(self, check, message)


def install():
    """Make every WebDriverWait dismiss notifications while it waits."""
    WebDriverWait.until = _until_dismissing_notifications
