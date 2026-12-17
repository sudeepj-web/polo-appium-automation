"""Shared fixtures.

Logging in is expensive: each login asks the backend for an OTP, and the
backend rate-limits OTPs. So the suite logs in only when it has to.

- `appium_driver`: a new Appium session per test, app launched as-is. Mark
  the test with `@pytest.mark.fresh_app` to clear app data first and start
  logged out on the login screen. Used by the login-flow tests.
- `chat_home`: for every test that runs as the sender (home, chat and
  profile tests). They all share ONE Appium session for the whole run. It
  keeps app data, so if the app is already logged in as the sender (from the
  login tests, or left over from the previous run) no OTP is used at all.
  It logs in only when the app is logged out or logged in as someone else.
  The app is restarted before every test so each one starts on the dashboard.
- `receiver_driver`: for the receiver check. Uses the same shared session,
  switched to the receiver's account (one login).

Run order (see `pytest_collection_modifyitems`):
1. Login tests first. The last one logs in as the sender, and the shared
   session then reuses that login.
2. All other sender tests, in file order.
3. `test_logout`, then the receiver check (which has to log in anyway).

A device runs one Appium session at a time, so a fixture that needs its own
session closes the shared one first; it is reopened (still logged in) when
the next sender test needs it.

Notifications from other users (see pages/notifications.py): banners are
turned off on the device for the run and turned back on at the end, and any
wait that keeps failing swipes away a notification that covers the app.
"""
import inspect
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from appium import webdriver
from appium.webdriver.webdriver import WebDriver

from config.capabilities import APP_PACKAGE, APPIUM_SERVER_URL, get_android_options
from config.test_data import (
    MOBILE_NUMBER,
    RECEIVER_MOBILE_NUMBER,
    RECEIVER_PROFILE_NAME,
    SENDER_PROFILE_NAME,
    TEST_OTP,
)
from pages import notifications
from pages.login_page import LoginPage
from pages.profile_page import ProfilePage, SettingsPage
from utils import device

try:  # Allure report (see scripts/run_regression.sh); optional
    import allure
except ImportError:
    allure = None

FAILURE_DIR = Path(__file__).parent / "reports" / "failures"
CAMERA_PACKAGE = "com.android.camera2"

# Every wait in the suite swipes away notifications that cover the app.
notifications.install()


@pytest.fixture(scope="session", autouse=True)
def no_notification_banners():
    """Turn notification banners off for the run, and back on afterwards."""
    try:
        previous = device.heads_up_setting()
        device.turn_off_notification_banners()
        print(f"\n[notifications] Banners off for this run (was {previous!r})")
    except Exception as exc:  # e.g. adb not on PATH: the backup check still works
        print(f"\n[notifications] Could not turn banners off: {exc}")
        yield
        return
    yield
    try:
        device.restore_notification_banners(previous)
    except Exception as exc:
        print(f"\n[notifications] Could not turn banners back on: {exc}")


# ---------- Run order ----------

LOGIN_TEST_FILE = "test_login.py"
# Runs last among the login tests, so the app is left logged in as the sender.
LAST_LOGIN_TEST = "test_login_with_mobile_number"
# Run after everything else, in this order.
RUN_LAST = ("test_logout", "test_receiver_gets_all_messages_and_calls")


def pytest_collection_modifyitems(session, config, items):
    """Order the run so the fewest logins are needed (see module docstring).
    The sort is stable, so tests keep their file order within each group."""
    def rank(item):
        name = getattr(item, "originalname", item.name)
        if item.path.name == LOGIN_TEST_FILE:
            return (0, 1 if name == LAST_LOGIN_TEST else 0)
        if name in RUN_LAST:
            return (2, RUN_LAST.index(name))
        return (1, 0)

    items.sort(key=rank)
    _label_for_report(items)


# ---------- Failure artifacts ----------

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Remember each phase's result on the test so fixtures can see failures,
    and save the screen the moment a test fails (while the failing screen is
    still showing, and so the report shows it on the test itself)."""
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)
    if report.failed and report.when in ("setup", "call"):
        driver = _driver_of(item)
        if driver is not None:
            _save_screen(item, driver)


def _driver_of(item):
    """The Appium session a test was using, if any."""
    for value in getattr(item, "funcargs", {}).values():
        for candidate in (value, getattr(value, "driver", None)):  # driver or page object
            if isinstance(candidate, WebDriver):
                return candidate
    return _shared["driver"]


def _save_screen(item, driver):
    """Save a screenshot and the screen layout to reports/failures and
    attach both to the test in the Allure report. Once per test."""
    if getattr(item, "_screen_saved", False):
        return
    item._screen_saved = True
    FAILURE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        screenshot = driver.get_screenshot_as_png()
        layout = driver.page_source
        (FAILURE_DIR / f"{item.name}.png").write_bytes(screenshot)
        (FAILURE_DIR / f"{item.name}.xml").write_text(layout)
        if allure is not None:
            allure.attach(screenshot, "Screenshot at failure", allure.attachment_type.PNG)
            allure.attach(layout, "Screen layout at failure", allure.attachment_type.XML)
    except Exception as exc:  # never hide the real failure
        print(f"\nCould not save failure artifacts: {exc}")


def _save_failure_artifacts(request, driver):
    """Fixture teardown backup: save the screen if the test failed and it
    wasn't saved already."""
    failed = any(
        getattr(request.node, f"rep_{phase}", None) is not None
        and getattr(request.node, f"rep_{phase}").failed
        for phase in ("setup", "call")
    )
    if failed:
        _save_screen(request.node, driver)


# ---------- Allure report: names and grouping ----------

# Area of the app each test file covers (the report's "Behaviors" grouping).
FEATURES = {
    "test_login.py": "Login",
    "test_home_page.py": "Home",
    "test_chat_page.py": "Inbox & Chat",
    "test_profile_page.py": "Profile & Settings",
}
TEST_CASE_COMMENT = re.compile(r"#\s*TEST CASE\s+([A-Z]+-\d+):\s*(.+)")


def test_case_of(function):
    """("LOGIN-02", "Empty / 5-digit ...") from the `# TEST CASE` comment
    above a test, or None."""
    match = TEST_CASE_COMMENT.search(inspect.getcomments(function) or "")
    return (match.group(1), match.group(2).strip()) if match else None


def _label_for_report(items):
    """Name each test in the Allure report by its test case ID and summary,
    e.g. "LOGIN-02: Empty / 5-digit / 9-digit phone number is rejected
    [5_digits]", and group it under its app area. Done at collection time,
    so skipped tests are labelled too."""
    if allure is None:
        return
    for item in items:
        function = getattr(item, "function", None)
        if function is None:
            continue
        case = test_case_of(function)
        if case:
            if not hasattr(function, "__allure_display_name__"):
                summary = case[1].replace("{", "{{").replace("}", "}}")
                suffix = " [{param_id}]" if hasattr(item, "callspec") else ""
                function.__allure_display_name__ = f"{case[0]}: {summary}{suffix}"
            item.add_marker(allure.tag(case[0]))
        feature = FEATURES.get(item.path.name)
        if feature:
            item.add_marker(allure.parent_suite("Polo Android regression"))
            item.add_marker(allure.suite(feature))
            item.add_marker(allure.feature(feature))


# ---------- Sessions ----------

def _start_driver(fresh_app):
    driver = webdriver.Remote(
        APPIUM_SERVER_URL,
        options=get_android_options(fresh_app=fresh_app),
    )
    try:
        LoginPage(driver).wait_for_app_start()
    except Exception:
        driver.quit()
        raise
    return driver


def _quit_quietly(driver):
    try:
        driver.quit()
    except Exception:
        pass  # session already gone


def _restart_app(driver):
    """Restart the app. Also ends any call or camera screen left open."""
    driver.terminate_app(CAMERA_PACKAGE)
    driver.terminate_app(APP_PACKAGE)
    driver.activate_app(APP_PACKAGE)
    LoginPage(driver).wait_for_app_start()


@dataclass(frozen=True)
class Account:
    key: str
    mobile_number: str
    profile_name: str  # name shown on My Profile, to tell who is logged in


SENDER = Account("sender", MOBILE_NUMBER, SENDER_PROFILE_NAME)
RECEIVER = Account("receiver", RECEIVER_MOBILE_NUMBER, RECEIVER_PROFILE_NAME)

# The one shared session and the account it is logged in as.
_shared = {"driver": None, "account": None}


def _close_shared_session():
    driver = _shared["driver"]
    _shared.update(driver=None, account=None)
    if driver is not None:
        _quit_quietly(driver)


def _session_alive(driver):
    try:
        driver.current_package  # a cheap round trip to the device
        return True
    except Exception:
        return False


def _logged_in_name(driver):
    """Name on My Profile; the app is restarted afterwards (back on the dashboard)."""
    profile = ProfilePage(driver)
    profile.open()
    name = profile.wait_visible(profile.NAME).text
    _restart_app(driver)
    return name


def _is_same_person(shown_name, expected_name):
    return expected_name.strip().lower() in shown_name.strip().lower()


def _start_logged_in(account):
    """A session logged in as `account`, using an OTP only when needed."""
    driver = _start_driver(fresh_app=False)
    login = LoginPage(driver)
    try:
        if not login.is_dashboard_loaded():
            # Logged out: just log in (no need to clear app data).
            login.ensure_logged_in(account.mobile_number, TEST_OTP)
            return driver
        shown = _logged_in_name(driver)
        if _is_same_person(shown, account.profile_name):
            print(f"\nReusing the existing login as the {account.key} ({shown}): no OTP used")
            return driver
        print(
            f"\nApp is logged in as {shown!r}, but the {account.key} is "
            f"{account.profile_name!r}: logging in again"
        )
    except Exception:
        _quit_quietly(driver)
        raise

    # Someone else is logged in: clear app data and log in.
    _quit_quietly(driver)
    driver = _start_driver(fresh_app=True)
    try:
        LoginPage(driver).ensure_logged_in(account.mobile_number, TEST_OTP)
    except Exception:
        _quit_quietly(driver)
        raise
    return driver


def _ensure_english(driver):
    """Make sure the app is in English, which the tests' checks expect.

    The language is saved on the account, so a run that stopped halfway
    through the language test (PROFILE-11) leaves the app in Hindi for the
    next run, and many tests then fail on text. Checked once per session,
    on the Settings page (labels are known in both languages).
    """
    try:
        profile = ProfilePage(driver)
        profile.open()
        profile.open_settings()
        settings = SettingsPage(driver)
        labels = list(settings.label_texts().values())
        if labels == list(SettingsPage.LABELS["Hindi"]):
            print("\nApp was left in Hindi (by an earlier run): switching back to English")
            settings.change_language("English")
            settings.wait_for_labels("English")
    except Exception as exc:  # don't block the run; tests will show the problem
        print(f"\nCould not check the app language: {exc}")
    _restart_app(driver)


def _shared_driver(account):
    """The shared session, logged in as `account` (reused when it already is)."""
    driver = _shared["driver"]
    if driver is not None and _shared["account"] == account.key and _session_alive(driver):
        return driver
    _close_shared_session()
    driver = _start_logged_in(account)
    _ensure_english(driver)
    _shared.update(driver=driver, account=account.key)
    return driver


def pytest_sessionfinish(session, exitstatus):
    _close_shared_session()


# ---------- Fixtures ----------

@pytest.fixture
def appium_driver(request):
    """A session of its own (closes the shared one: one session per device)."""
    _close_shared_session()
    fresh_app = request.node.get_closest_marker("fresh_app") is not None
    driver = _start_driver(fresh_app)
    yield driver
    _save_failure_artifacts(request, driver)
    driver.quit()


@pytest.fixture
def sender_driver():
    """The shared session, logged in as the sender."""
    return _shared_driver(SENDER)


@pytest.fixture
def chat_home(request, sender_driver):
    """Restart the app (still logged in) so the test starts on the dashboard.

    If an earlier test logged out, this logs in again first.
    """
    _restart_app(sender_driver)
    login = LoginPage(sender_driver)
    if not login.is_dashboard_loaded():
        print("\nApp was logged out: logging in as the sender again")
        login.ensure_logged_in(MOBILE_NUMBER, TEST_OTP)
    login.verify_dashboard_loaded()
    yield sender_driver
    _save_failure_artifacts(request, sender_driver)


@pytest.fixture
def receiver_driver(request):
    """The shared session, switched to the receiver's account."""
    driver = _shared_driver(RECEIVER)
    _restart_app(driver)
    LoginPage(driver).verify_dashboard_loaded()
    yield driver
    _save_failure_artifacts(request, driver)
