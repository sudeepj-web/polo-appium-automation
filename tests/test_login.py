"""Login flow tests.

Every test clears the app's data first (fresh_app), so the app opens logged
out on the login screen, and the Google "Choose a phone number" sheet is
closed. All tests use the account in config/test_data.py.

These tests run first in a full run, and test_login_with_mobile_number runs
last among them. It leaves the app logged in as the sender, so the home,
chat and profile tests reuse that login instead of asking for another OTP.

OTPs: each flow that reaches the OTP screen asks the backend to send a real
OTP, and the backend rate-limits OTPs. A full run of this file requests 6:
login 1, resend 2, re-enter 2, wrong OTP 1. The invalid phone number and age
checks request none.

Not covered here: that the backend itself refuses a login without the age
confirmation. The app never sends that request without the checkbox ticked,
so it can only be checked with an API test against the login endpoint.
"""
import pytest

from config.test_data import MOBILE_NUMBER, TEST_OTP, WRONG_OTP
from pages.login_page import LoginPage

pytestmark = [pytest.mark.login, pytest.mark.fresh_app]

# Indian mobile numbers have 10 digits.
PHONE_NUMBER_LENGTH = 10


def start_login(login_page, age_confirmed=True):
    """Shared first steps: open the phone number screen, set the age
    checkbox, type the phone number and tap Continue (Get OTP)."""
    login_page.open_mobile_number_screen()
    login_page.set_age_checkbox(age_confirmed)
    login_page.enter_mobile_number(MOBILE_NUMBER)
    login_page.click_continue()


# ---------- Phone number screen: rejected input (no OTP is sent) ----------

# TEST CASE LOGIN-01: Age checkbox unticked -> Continue must not send an OTP
def test_cannot_continue_without_age_confirmation(appium_driver):
    """Age check: the app must not continue without the age checkbox.

    Checks:
    - With the age checkbox unticked, tapping Continue does not open the
      OTP screen (no OTP is sent).
    - The phone number screen stays open.
    """
    login_page = LoginPage(appium_driver)

    # Phone number entered, age checkbox left unticked, Continue tapped
    start_login(login_page, age_confirmed=False)

    assert not login_page.is_otp_screen_shown_within(5), (
        "Age verification failed: OTP screen opened without the age checkbox"
    )
    assert login_page.is_mobile_number_screen_loaded(), (
        "Expected to stay on the mobile number screen"
    )


# TEST CASE LOGIN-02: Empty / 5-digit / 9-digit phone number is rejected (no OTP screen)
@pytest.mark.parametrize(
    "number",
    ["", "12345", MOBILE_NUMBER[:-1]],
    ids=["empty", "5_digits", "9_digits"],
)
def test_invalid_phone_number_is_rejected(appium_driver, number):
    """An empty or too-short phone number can't get an OTP.

    Checks (age checkbox ticked, so only the number is wrong):
    - Continue is either disabled, or tapping it does not open the OTP screen.
    - The phone number screen stays open.
    The app's error message, if any, is printed in the report.
    """
    login_page = LoginPage(appium_driver)
    login_page.open_mobile_number_screen()
    login_page.set_age_checkbox(True)
    login_page.enter_mobile_number(number)

    tapped = login_page.tap_continue_if_enabled()
    message = login_page.error_message() if tapped else ""
    print(f"\nNumber {number!r}: Continue {'tapped' if tapped else 'disabled'}; message: {message!r}")

    assert not login_page.is_otp_screen_shown_within(5), (
        f"OTP screen opened for an invalid phone number {number!r}"
    )
    assert login_page.is_mobile_number_screen_loaded(), (
        "Expected to stay on the mobile number screen"
    )


# TEST CASE LOGIN-03: Phone field does not accept more than 10 digits
def test_phone_number_longer_than_10_digits_is_not_accepted(appium_driver):
    """The field does not take more than 10 digits.

    Checks:
    - After typing 11 digits, either the field holds at most 10 digits, or
      Continue is disabled.
    Continue is never tapped here: a cut-off number could be a real person's
    number, and they would get an OTP text.
    """
    login_page = LoginPage(appium_driver)
    login_page.open_mobile_number_screen()
    login_page.set_age_checkbox(True)
    login_page.enter_mobile_number(MOBILE_NUMBER + "1")

    digits = login_page.mobile_number_text()
    print(f"\nField holds {digits!r} ({len(digits)} digits)")
    assert len(digits) <= PHONE_NUMBER_LENGTH or not login_page.is_continue_enabled(), (
        f"Field accepted {len(digits)} digits and Continue is enabled"
    )


# ---------- OTP screen ----------

# TEST CASE LOGIN-04: Incomplete and wrong OTP don't log in; correct OTP then works
def test_wrong_otp_is_rejected_then_correct_otp_logs_in(appium_driver):
    """Incomplete and wrong OTPs don't log in; the right OTP still works.

    Checks (one OTP request):
    - With one digit missing, nothing happens: no login, still on the OTP screen.
    - A wrong OTP (every digit different) does not log in and stays on the
      OTP screen. The app's error message, if any, is printed in the report.
    - The right OTP afterwards logs in and the dashboard loads (a wrong
      attempt doesn't lock the user out).
    """
    login_page = LoginPage(appium_driver)
    start_login(login_page)
    assert login_page.is_otp_screen_shown_within(20), "OTP screen did not appear"

    # Incomplete OTP
    login_page.enter_otp(TEST_OTP[:-1])
    assert not login_page.is_dashboard_shown_within(5), "Logged in with an incomplete OTP"
    assert login_page.is_otp_screen_shown_within(2), "Left the OTP screen with an incomplete OTP"

    # Wrong OTP
    login_page.clear_otp()
    login_page.enter_otp(WRONG_OTP)
    message = login_page.error_message()
    print(f"\nWrong OTP message: {message!r}")
    assert not login_page.is_dashboard_shown_within(8), (
        f"Logged in with a wrong OTP ({WRONG_OTP})"
    )
    assert login_page.is_otp_screen_shown_within(2), "Left the OTP screen after a wrong OTP"

    # Right OTP still works
    login_page.clear_otp()
    login_page.enter_otp(TEST_OTP)
    assert login_page.verify_dashboard_loaded(), (
        "Correct OTP did not log in after a wrong attempt"
    )


# ---------- Logging in ----------

# TEST CASE LOGIN-05: Resend OTP after the countdown, then log in
def test_resend_otp_then_login(appium_driver):
    """Resend OTP, then log in.

    Checks:
    - Continue opens the OTP screen.
    - RESEND OTP becomes available (after its countdown) and can be tapped;
      the app stays on the OTP screen.
    - Entering the OTP after resending logs in and the dashboard loads.
    """
    login_page = LoginPage(appium_driver)

    # Phone number + age checkbox -> Continue -> OTP screen
    start_login(login_page)
    assert login_page.is_otp_screen_shown_within(20), "OTP screen did not appear"

    # Wait out the countdown, tap RESEND OTP, still on the OTP screen
    login_page.click_resend_otp()
    assert login_page.is_otp_screen_shown_within(10), (
        "Left the OTP screen after tapping RESEND OTP"
    )

    # OTP -> dashboard
    login_page.enter_otp(TEST_OTP)
    assert login_page.verify_dashboard_loaded(), (
        "Login failed: dashboard did not load after resending the OTP"
    )


# TEST CASE LOGIN-06: Go back from OTP screen, re-enter phone number, then log in
def test_reenter_phone_number_then_login(appium_driver):
    """Go back from the OTP screen to fix the number, then log in.

    Checks:
    - Continue opens the OTP screen.
    - "re-enter phone number" goes back to the phone number screen.
    - Entering the number again and tapping Continue opens the OTP screen
      again, and entering the OTP logs in and the dashboard loads.
    """
    login_page = LoginPage(appium_driver)

    # First attempt -> OTP screen
    start_login(login_page)
    assert login_page.is_otp_screen_shown_within(20), "OTP screen did not appear"

    # "re-enter phone number" -> back to the phone number screen
    login_page.click_edit_number()
    login_page.open_mobile_number_screen()

    # Second attempt -> OTP -> dashboard
    login_page.enter_mobile_number(MOBILE_NUMBER)
    login_page.click_continue()
    login_page.enter_otp(TEST_OTP)
    assert login_page.verify_dashboard_loaded(), (
        "Login failed after re-entering the phone number"
    )


# TEST CASE LOGIN-07: Normal login with phone number + OTP (leaves app logged in as sender)
def test_login_with_mobile_number(appium_driver):
    """Normal login. Runs last in this file (see conftest.py): the app stays
    logged in as the sender for the rest of the run.

    Checks:
    - With the age checkbox ticked, Continue opens the OTP screen.
    - Entering the OTP logs in (the app submits it by itself) and the
      home dashboard loads.
    """
    login_page = LoginPage(appium_driver)

    # Phone number + age checkbox -> Continue
    start_login(login_page)

    # OTP -> dashboard
    login_page.enter_otp(TEST_OTP)
    assert login_page.verify_dashboard_loaded(), (
        "Login failed: dashboard did not load after OTP verification"
    )
