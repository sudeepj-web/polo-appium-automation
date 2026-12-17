"""Profile tab tests: My Profile, Edit Details and Settings.

All tests reuse the sender's existing login (see conftest.py) and restart
the app before each test. What they change on the account:
- Edit Details (fields check): nothing; Save is tapped with no change.
- Edit Details (saved after restart): bio and place-to-meet are changed,
  checked after an app restart, and then put back.
- Deactivate Account and Hide my app: the dialogs are opened and cancelled.
- Language: switched to Hindi and back to English.
- Logout runs near the end of the whole run, because it logs the device out.
"""
from datetime import datetime

import pytest

from pages.profile_page import ProfilePage, SettingsPage
from utils.device import app_is_visible_in_launcher

pytestmark = pytest.mark.profile


@pytest.fixture
def profile(chat_home):
    """The Profile tab, logged in as the sender."""
    page = ProfilePage(chat_home)
    page.open()
    return page


@pytest.fixture
def settings(profile):
    """Settings (Profile -> three dots -> Settings)."""
    profile.open_settings()
    return SettingsPage(profile.driver)


# ---------- Profile tab ----------

# TEST CASE PROFILE-01: Profile tab opens My Profile with all details shown
def test_profile_tab_opens(chat_home):
    """Navigation to the Profile tab.

    Checks:
    - Tapping Profile in the bottom bar opens "My Profile".
    - It shows the user's name, city, age, position and place to meet,
      plus the Edit Details button and the three-dot menu.
    """
    profile = ProfilePage(chat_home)
    profile.open()

    details = profile.shown_details()
    print(f"\nMy Profile: {details}")
    assert all(details.values()), f"Some profile details are empty: {details}"
    assert profile.is_present(profile.EDIT_DETAILS_BUTTON), "Edit Details button missing"
    assert profile.is_present(profile.MENU_BUTTON), "Three-dot menu missing"


# TEST CASE PROFILE-02: Edit Details: all fields editable; Save with no change
def test_edit_details_fields_are_editable_and_save_works(profile):
    """Edit Details: everything is editable, nothing is changed, Save works.

    Checks:
    - Edit Details opens "Edit Profile" with the current values filled in.
    - Nickname, day / month / year of birth and bio are enabled and take
      keyboard focus when tapped (no text is typed).
    - Position opens its picker; it is closed without choosing anything.
    - The place-to-meet YES/NO toggle switches, and is switched straight back.
    - All values are the same as before; tapping Save goes back to
      "My Profile", which still shows the same details.
    """
    before = profile.shown_details()

    profile.open_edit_details()
    values_before = profile.field_values()

    # Each field is editable (tap -> focused), without typing anything
    for name, locator in profile.EDITABLE_FIELDS.items():
        assert profile.field_is_editable(locator), f"{name} field is not editable"
    assert profile.position_picker_opens(), "Position picker did not open"

    # Place to meet toggles, then goes back to the original answer
    original = profile.place_answer()
    other = "NO" if original == "YES" else "YES"
    profile.tap_place(other)
    assert profile.place_answer() == other, "Place-to-meet toggle did not switch"
    profile.tap_place(original)
    assert profile.place_answer() == original, "Place-to-meet toggle did not switch back"

    # Nothing changed -> Save
    assert profile.field_values() == values_before, "A value changed while checking the fields"
    profile.save()
    profile.wait_for_title("My Profile")
    assert profile.shown_details() == before, "Profile details changed after Save"


def _set_bio_and_place(profile, bio, place):
    """On Edit Profile: set bio and place-to-meet, then Save."""
    profile.set_field(profile.EDIT_BIO, bio)
    if profile.place_answer() != place:
        profile.tap_place(place)
    profile.save()
    profile.wait_for_title("My Profile")


# TEST CASE PROFILE-03: Edit Details: changed bio + place-to-meet persist after restart (then restored)
def test_edit_details_changes_are_saved_after_restart(profile):
    """Edit Details: a changed bio and place-to-meet are really saved.

    Checks:
    - A new bio (with the time in it, so it differs on every run) and the
      other place-to-meet answer are saved; Save goes back to My Profile.
    - After restarting the app, Edit Profile shows the new bio and answer,
      and every other field (nickname, birth date, position) is unchanged.
    Afterwards the original bio and answer are put back, even if a check
    failed, and that is checked too.
    """
    profile.open_edit_details()
    original = profile.field_values()
    new_bio = f"Automation check {datetime.now():%d %b %H:%M:%S}"
    new_place = "NO" if original["Place to meet"] == "YES" else "YES"

    try:
        _set_bio_and_place(profile, new_bio, new_place)

        profile.reopen_edit_details()
        after = profile.field_values()
        assert after["Bio"] == new_bio, f"Bio not saved: shows {after['Bio']!r}"
        assert after["Place to meet"] == new_place, "Place-to-meet answer not saved"
        unchanged = {k: v for k, v in original.items() if k not in ("Bio", "Place to meet")}
        changed = {k: after[k] for k in unchanged if after[k] != unchanged[k]}
        assert not changed, f"Other fields changed: {changed} (were {unchanged})"
    finally:
        # Put the original values back, from a clean start
        profile.reopen_edit_details()
        _set_bio_and_place(profile, original["Bio"], original["Place to meet"])

    profile.reopen_edit_details()
    assert profile.field_values() == original, "Original profile values were not restored"


# TEST CASE PROFILE-04: Settings -> Premium Settings shows membership details
def test_settings_premium(settings):
    """Premium Settings.

    Checks:
    - The Premium Settings button opens the "Premium Settings" page with the
      membership details; back returns to Settings.
    """
    settings.tap_item(settings.PREMIUM_SETTINGS)
    assert settings.wait_visible(settings.PAGE_HEADER).text == "Premium Settings"
    assert settings.is_visible_within(settings.PREMIUM_MEMBER_SINCE, 10), "Membership details missing"
    settings.back_to_settings()


# TEST CASE PROFILE-05: Settings -> Terms / Privacy / Child Safety open in the browser
@pytest.mark.parametrize("page,expected_text", [
    ("terms", "Terms of Use"),
    ("privacy", "Privacy"),
    ("child_safety", "Safety & Child Protection Policy"),
], ids=["terms_and_conditions", "privacy_policy", "safety_and_child_protection"])
def test_settings_policy_pages(settings, page, expected_text):
    """Terms & Conditions, Privacy Policy, Safety & Child Protection Policy.

    Each opens in the browser. Checks:
    - The row opens Chrome with a web address, and the page shows its title.
    - Going back returns to Settings.
    """
    locator = {"terms": settings.TERMS, "privacy": settings.PRIVACY_POLICY,
               "child_safety": settings.CHILD_SAFETY}[page]
    url = settings.open_in_browser(locator)
    print(f"\n{page}: {url}")
    assert url, "Browser opened without a web address"
    assert settings.page_text_visible(expected_text), f'"{expected_text}" not shown on the page'
    settings.back_to_settings()


# TEST CASE PROFILE-06: Settings -> Invoice lists invoices
def test_settings_invoice(settings):
    """Invoice.

    Checks:
    - Invoice opens the list of invoices with a receipt number, status and
      a VIEW button. (Nothing is downloaded.)
    """
    settings.tap_item(settings.INVOICE)
    receipt = settings.wait_visible(settings.INVOICE_RECEIPT_ID).text
    state = settings.driver.find_element(*settings.INVOICE_STATE).text
    print(f"\nInvoice {receipt}: {state}")
    assert receipt and state, "Invoice details missing"
    assert settings.is_present(settings.INVOICE_VIEW), "VIEW button missing"
    settings.back_to_settings()


# TEST CASE PROFILE-07: Settings -> Contact Us form opens
def test_settings_contact_us(settings):
    """Contact Us.

    Checks:
    - Contact Us opens the "Contact Us" form with a title box, a details box
      and a Submit button. (Nothing is typed or submitted.)
    """
    settings.tap_item(settings.CONTACT_US)
    assert settings.wait_visible(settings.PAGE_HEADER).text == "Contact Us"
    for locator in (settings.CONTACT_TITLE_FIELD, settings.CONTACT_DETAILS_FIELD, settings.CONTACT_SUBMIT):
        assert settings.is_present(locator), f"{locator[1]} missing on Contact Us"
    settings.back_to_settings()


# TEST CASE PROFILE-08: Settings -> Blocked Users page opens
def test_settings_blocked_users(settings):
    """Blocked Users.

    Checks:
    - Blocked Users opens its page, showing either blocked people or
      "No Blocked Users".
    """
    settings.tap_item(settings.BLOCKED_USERS)
    ProfilePage(settings.driver).wait_for_title("Blocked Users")
    assert settings.is_visible_within(settings.BLOCKED_NAME, 5) or settings.is_present(settings.BLOCKED_EMPTY), (
        "Blocked Users page shows neither a list nor the empty message"
    )
    settings.back_to_settings()


# TEST CASE PROFILE-09: Settings -> Hide my app -> No: app icon stays
def test_settings_hide_my_app_cancel(settings):
    """Hide my app (cancelled).

    Checks:
    - "Hide my app" asks to confirm hiding the app.
    - Tapping No closes the question, stays on Settings, and the Polo icon
      is still in the phone's launcher. (Yes is never tapped: hiding the app
      removes the icon the tests start the app with.)
    """
    settings.tap_item(settings.HIDE_APP)
    assert settings.wait_visible(settings.HIDE_TITLE).text, "Hide app question not shown"
    settings.click(settings.HIDE_NO)
    assert settings.is_shown(), "Did not stay on Settings after No"
    assert app_is_visible_in_launcher(), "Polo icon is missing from the launcher"


# TEST CASE PROFILE-10: Settings -> Deactivate Account -> Cancel
def test_settings_deactivate_account_cancel(settings):
    """Deactivate Account (cancelled).

    Checks:
    - Deactivate Account opens the "close your account?" sheet with a
      confirm and a cancel button.
    - Tapping cancel closes it and stays on Settings. (Confirm is never tapped.)
    """
    settings.tap_item(settings.DEACTIVATE)
    assert settings.wait_visible(settings.DEACTIVATE_TITLE).text, "Deactivate sheet not shown"
    assert settings.is_present(settings.DEACTIVATE_CONFIRM), "Confirm button missing"
    settings.click(settings.DEACTIVATE_CANCEL)
    assert settings.is_shown(), "Did not stay on Settings after cancelling"
    assert not settings.is_present(settings.DEACTIVATE_TITLE), "Deactivate sheet still open"


# TEST CASE PROFILE-11: Switch language to Hindi and back to English
def test_settings_language_hindi_then_english(settings):
    """Change language to Hindi and back to English.

    Checks:
    - The language icon (top right of Settings) offers English and Hindi.
    - After choosing Hindi, Settings shows Hindi labels
      ("App Hide Karein", "Account band kare").
    - After choosing English again, the labels are back to
      "Hide my app" and "Deactivate Account".
    """
    try:
        settings.change_language("Hindi")
        settings.wait_for_labels("Hindi")
    finally:
        settings.change_language("English")
    settings.wait_for_labels("English")


# TEST CASE PROFILE-12: Logout returns to the login screen (runs near the end of the run)
def test_logout(settings):
    """Logout (runs near the end of the whole run, see conftest.py).

    Checks:
    - Logout asks "Log out of your account?".
    - Confirming logs out: the app returns to the login screen.
    """
    from pages.login_page import LoginPage

    settings.tap_item(settings.LOGOUT)
    assert settings.wait_visible(settings.LOGOUT_TITLE).text, "Logout question not shown"
    settings.click(settings.LOGOUT_CONFIRM)

    login = LoginPage(settings.driver)
    login.wait_for_app_start(timeout=30)
    assert login.is_mobile_number_screen_loaded() or login.is_present(login.EDIT_NUMBER_BUTTON), (
        "Login screen did not show after logging out"
    )
