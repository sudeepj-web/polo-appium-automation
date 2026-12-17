"""Chat page tests.

All tests reuse the sender's existing login (see conftest.py) and restart
the app before each test, so every test starts from the dashboard. Tests
on the chat screen open the chat with the favourite user ("King of ypolo")
first.

How "a new message appeared" is checked: the test notes the messages on
screen before the action, then waits until the newest message at the bottom
is a new one of the expected type (text, voice, call, photo, video, location).

The receiver check runs at the very end of the run (see conftest.py). It
logs in as the receiver ("King of ypolo") and checks that everything the
earlier tests sent actually arrived on the other side.
"""
import os
import re
import time

import pytest
from selenium.webdriver.support.ui import WebDriverWait

from config.test_data import FAVOURITE_USER_NAME, SENDER_NAME_FOR_RECEIVER
from pages.chat_page import ChatPage, Message
from pages.chat_settings_page import SUBMIT_REPORTS, ChatSettingsPage
from pages.inbox_page import InboxPage
from pages.profile_page import ProfilePage, SettingsPage

pytestmark = pytest.mark.chat

PAYWALL_HINT = "(if a premium paywall appeared, the test account lacks chat access)"


@pytest.fixture
def favourite_chat(chat_home):
    """Open the chat with the favourite user: Inbox -> Favourites -> user,
    and wait until the old messages have loaded."""
    chat_page = ChatPage(chat_home)
    chat_page.open_inbox()
    chat_page.open_favourite_chat(FAVOURITE_USER_NAME)
    assert chat_page.is_chat_open(), (
        f'Chat with "{FAVOURITE_USER_NAME}" did not open {PAYWALL_HINT}'
    )
    chat_page.wait_for_conversation_loaded()
    return chat_page


def expected_media_kind(view_once):
    """View once shows as a "(1) Photo/Video" pill; view many times as a thumbnail."""
    return "view_once" if view_once else "media"


# ---------- Getting to the chat screen ----------

# TEST CASE CHAT-01: Open a chat from a profile's Message button
def test_open_chat_from_dashboard_profile(chat_home):
    """Open a chat from someone's profile.

    Checks:
    - Tapping the first user card on the dashboard opens their profile.
    - The Message button on the profile works.
    - The chat (message) page opens, with the message box and message list.
    """
    chat_page = ChatPage(chat_home)

    # Dashboard -> first user card -> their profile page
    chat_page.open_first_user_card()

    # Profile page -> Message
    chat_page.click_message_on_profile()

    # Lands on the message page; the test stops here.
    assert chat_page.is_chat_open(), (
        f"Message page did not open from the profile {PAYWALL_HINT}"
    )


# TEST CASE CHAT-02: Open a chat from Inbox -> Favourites
def test_open_chat_from_inbox_favourites(chat_home):
    """Open a chat from the Inbox's Favourites section.

    Checks:
    - The Inbox tab opens.
    - The favourite user ("King of ypolo") is shown in Favourites and can be tapped.
    - The chat (message) page with that user opens.
    """
    chat_page = ChatPage(chat_home)

    # Dashboard -> Inbox
    chat_page.open_inbox()

    # The user is in the Favourites strip (not just in the chat list).
    # Wait for the strip first: the inbox shows a spinner while it loads.
    inbox = InboxPage(chat_home)
    WebDriverWait(chat_home, 30).until(
        lambda d: d.find_elements(*inbox.FAVOURITE_NAMES), "Favourites strip did not load"
    )
    favourites = inbox.favourite_names()
    assert any(FAVOURITE_USER_NAME.lower() in n.lower() for n in favourites), (
        f'"{FAVOURITE_USER_NAME}" is not in the Favourites strip: {favourites}'
    )

    # Inbox -> Favourites section -> saved user
    chat_page.open_favourite_chat(FAVOURITE_USER_NAME)

    # Lands on the message page; the test stops here.
    assert chat_page.is_chat_open(), (
        f'Message page did not open for favourite "{FAVOURITE_USER_NAME}" '
        f"{PAYWALL_HINT}"
    )


# ---------- On the chat screen ----------

# TEST CASE CHAT-03: Send a text message
def test_send_text_message(favourite_chat):
    """Send the text message "Hi".

    Checks:
    - Typing in the message box shows the Send button, and it can be tapped.
    - A new "Hi" message appears at the bottom of the chat.
    - The message box is empty again after sending.
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Type "Hi" and tap Send
    chat.type_message("Hi")
    chat.tap_send()

    # New "Hi" bubble at the bottom, and the box is cleared
    chat.wait_for_new_message(before, "text", "Hi")
    assert chat.input_text() in ("", "Enter message"), (
        "Message box was not cleared after sending"
    )


# TEST CASE CHAT-04: Record and send a 3-second voice message
def test_send_voice_message(favourite_chat):
    """Record and send a 3-second voice message.

    Checks:
    - The mic button opens the voice recorder.
    - Record starts the timer, and Stop stops it at 00:03.
    - After tapping Send, a new voice message appears in the chat,
      about 3 seconds long (00:03, or 00:04 allowing for rounding).
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Mic -> Record -> wait for 00:03 -> Stop
    recorded = chat.record_voice_message(seconds=3)
    assert recorded == "00:03", f"Recorder stopped at {recorded}, expected 00:03"

    # Send the recording
    chat.tap_send()

    # New voice message, about 3 seconds long
    voice = chat.wait_for_new_message(before, "voice", r"00:0[34]")
    print(f"\nVoice message sent, length {voice.text}")


# TEST CASE CHAT-05: Start an audio call, end it after 3 seconds
def test_audio_call_and_end_after_3_seconds(favourite_chat):
    """Start an audio call and hang up after 3 seconds.

    Checks:
    - The audio call button opens the audio call screen.
    - The call screen is still showing after 3 seconds (call didn't drop).
    - The end call button hangs up and returns to the chat.
    - A new call entry (e.g. "Canceled") appears in the chat.
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Tap the audio call button and wait for the call screen
    chat.start_audio_call()

    # Stay on the call for 3 seconds
    time.sleep(3)
    assert chat.is_on_call_screen(), "Audio call screen closed before 3 seconds"

    # Hang up -> back to the chat, with a new call entry
    chat.end_call()
    assert chat.is_chat_open(), "Did not return to the chat after ending the call"
    chat.wait_for_new_message(before, "call")


# TEST CASE CHAT-06: Start a video call, end it after 3 seconds
def test_video_call_and_end_after_3_seconds(favourite_chat):
    """Start a video call and hang up after 3 seconds.

    Checks:
    - The video call button opens the video call screen.
    - The call screen is still showing after 3 seconds (call didn't drop).
    - The end call button hangs up and returns to the chat.
    - A new call entry (e.g. "Canceled") appears in the chat.
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Tap the video call button and wait for the call screen
    chat.start_video_call()

    # Stay on the call for 3 seconds
    time.sleep(3)
    assert chat.is_on_call_screen(), "Video call screen closed before 3 seconds"

    # Hang up -> back to the chat, with a new call entry
    chat.end_call()
    assert chat.is_chat_open(), "Did not return to the chat after ending the call"
    chat.wait_for_new_message(before, "call")


# TEST CASE CHAT-07: Take and send a camera photo (view once / view many times)
@pytest.mark.parametrize("view_once", [True, False], ids=["view_once", "view_many_times"])
def test_take_and_share_photo(favourite_chat, view_once):
    """Take a photo with the camera and share it. Runs twice:
    once with "View once" and once with "View many time".

    Checks:
    - The media share button opens the media menu, and "Take photo" opens the camera.
      (If the "Clicked from camera" popup appears, the test taps Okay and continues.)
    - The camera's shutter and Done buttons work and bring the photo back to the app.
    - The preview shows the "View once" / "View many time" send buttons.
    - After sending, a new photo message appears in the chat:
        View once       -> shows as a "(1) Photo" label
        View many times -> shows as a photo thumbnail
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Media share -> Take photo -> shutter -> Done
    chat.take_photo()

    # Preview -> send as View once or View many time
    chat.wait_for_media_preview()
    chat.send_media(view_once=view_once)

    # New photo message of the matching type
    chat.wait_for_new_message(before, expected_media_kind(view_once), "Photo")


# TEST CASE CHAT-08: Record and send a 3-second video (view once / view many times)
@pytest.mark.parametrize("view_once", [True, False], ids=["view_once", "view_many_times"])
def test_take_and_share_3_second_video(favourite_chat, view_once):
    """Record a 3-second video with the camera and share it. Runs twice:
    once with "View once" and once with "View many time".

    Checks:
    - The media share button opens the media menu, and "Take video" opens the video camera.
    - Recording starts, runs for 3 seconds, and stops; Done brings it back to the app.
    - The preview shows the clip is about 3 seconds long (00:03 or 00:04),
      when the player's time is visible.
    - After sending, a new video message appears in the chat:
        View once       -> shows as a "(1) Video" label
        View many times -> shows as a video thumbnail with a play button
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Media share -> Take video -> record 3 seconds -> Done
    chat.take_video(seconds=3)

    # Preview -> check clip length -> send as View once or View many time
    chat.wait_for_media_preview()
    duration = chat.video_preview_duration()
    if duration is not None:
        assert duration in ("00:03", "00:04"), f"Recorded clip is {duration}, expected ~3s"
    chat.send_media(view_once=view_once)

    # New video message of the matching type
    chat.wait_for_new_message(before, expected_media_kind(view_once), "Video")


# TEST CASE CHAT-09: Share current location in chat
def test_share_current_location(favourite_chat):
    """Share the current location.

    Checks:
    - The media share button opens the media menu, and "Location" opens the map.
    - "Send your current location" can be tapped.
    - A new location message (map with an address) appears in the chat.
    """
    chat = favourite_chat
    before = chat.visible_messages()

    # Media share -> Location -> Send your current location
    chat.share_current_location()

    # New location message with an address
    location = chat.wait_for_new_message(before, "location", r".+")
    print(f"\nLocation sent: {location.text}")


# ---------- Inbox: search and filters ----------

# TEST CASE CHAT-10: Inbox search finds the receiver; back closes search
def test_inbox_search_finds_receiver_and_back(chat_home):
    """Search the inbox for "king", then go back.

    Checks:
    - The Search button on the inbox opens the search box.
    - Searching "king" lists the receiver's chat ("King of ypolo").
    - The back button closes search and lands back on the inbox page.
    """
    ChatPage(chat_home).open_inbox()
    inbox = InboxPage(chat_home)

    # Inbox -> Search -> type "king"
    inbox.search("king")

    # The receiver's chat is in the results
    found = inbox.wait_for_search_result(FAVOURITE_USER_NAME)
    print(f"\nSearch result: {found}")

    # Back -> inbox page again, search box gone
    inbox.close_search()
    assert inbox.is_inbox_shown(), "Inbox page did not show after closing search"
    assert not inbox.is_search_open(), "Search box is still open after tapping back"


# TEST CASE CHAT-11: Each inbox filter's options can be chosen and are saved (per filter)
@pytest.mark.parametrize("filter_name", ["distance", "age", "online", "have_place", "position"])
def test_filter_options_are_clickable_and_saved(chat_home, filter_name):
    """Use one inbox filter and check each choice is saved. Runs once per filter.

    A saved filter shows its value on the chip in orange (e.g. "Position  Top").
    Checks, per filter:
    - Distance: drag the slider to ~12 km, Save -> chip shows ~12 km;
                drag to ~3 km, Save -> chip shows ~3 km.
    - Age:      drag the lower thumb to ~35, Save -> chip shows "35-80" (about).
    - Online:   tap Yes -> chip shows "Yes"; tap No -> chip shows "No".
    - Have Place: tap Yes -> chip shows "Yes"; tap No -> chip shows "No".
    - Position: tap Top, Vers Top, Bottom, Vers Bottom, Versatile one by one
                (Save each time) -> Position is multi-select, so the chip lists
                every option chosen so far, e.g. "Top,Vers Top,Bottom".
    The app clears filters when it restarts, so each test starts clean.
    """
    ChatPage(chat_home).open_inbox()
    inbox = InboxPage(chat_home)

    if filter_name == "distance":
        for target_km, low, high in ((12, 10, 14), (3, 2, 4)):
            inbox.set_distance(target_km)
            value = inbox.wait_for_chip_value(inbox.DISTANCE)
            km = inbox._parse_km(value)
            assert low <= km <= high, f"Distance chip shows {value}, expected about {target_km} km"

    elif filter_name == "age":
        inbox.set_min_age(35)
        value = inbox.wait_for_chip_value(inbox.AGE)
        low, high = (int(x) for x in value.split("-"))
        assert 32 <= low <= 38 and high == 80, f"Age chip shows {value}, expected about 35-80"

    elif filter_name == "online":
        for option in inbox.ONLINE_OPTIONS:
            inbox.pick_online(option)
            inbox.wait_for_chip_value(inbox.ONLINE, option)

    elif filter_name == "have_place":
        for option in inbox.HAVE_PLACE_OPTIONS:
            inbox.pick_have_place(option)
            inbox.wait_for_chip_value(inbox.HAVE_PLACE, option)

    elif filter_name == "position":
        # Position is multi-select: each option tapped is added to the chip,
        # e.g. "Top,Vers Top,Bottom".
        chosen = []
        for option in inbox.POSITION_OPTIONS:
            inbox.pick_position(option)
            chosen.append(option)
            value = inbox.wait_for_chip_value(inbox.POSITION)
            shown = [part.strip() for part in value.split(",")]
            assert shown == chosen, f"Position chip shows {value!r}, expected {', '.join(chosen)}"


# TEST CASE CHAT-12: Apply all five inbox filters, then reset each
def test_reset_filters(chat_home):
    """Apply all five filters, then reset each one.

    Checks:
    - After applying Distance, Age, Online, Have Place and Position,
      every chip shows a value.
    - Tapping Reset in each filter clears it: the chip goes back to just
      its name (no value shown).
    """
    ChatPage(chat_home).open_inbox()
    inbox = InboxPage(chat_home)

    # Apply all five filters
    inbox.set_distance(12)
    inbox.set_min_age(35)
    inbox.pick_online("Yes")
    inbox.pick_have_place("Yes")
    inbox.pick_position("Top")
    for flt in inbox.ALL_FILTERS:
        inbox.wait_for_chip_value(flt)

    # Reset each one and check the chip is cleared
    for flt in inbox.ALL_FILTERS:
        inbox.reset_filter(flt)
        inbox.wait_for_chip_cleared(flt)


# ---------- Chat screen: scrolling ----------

# TEST CASE CHAT-13: Scroll up through chat history and back down
def test_chat_scroll(favourite_chat):
    """Scroll up through the chat history and back down.

    Checks:
    - Scrolling up shows different (older) messages than at the start.
    - Scrolling back down returns to the newest message at the bottom.
    """
    chat = favourite_chat
    at_start = chat.visible_messages()

    # Scroll up a few times -> older messages
    for _ in range(3):
        chat.scroll_messages("up")
    after_up = chat.visible_messages()
    assert after_up and after_up != at_start, "Chat did not scroll up to older messages"

    # Scroll down until the bottom -> newest message again
    for _ in range(10):
        if not chat.scroll_messages("down"):
            break
    at_end = chat.visible_messages()
    assert at_end and at_end[-1] == at_start[-1], (
        f"Did not return to the newest message: expected {at_start[-1]}, "
        f"bottom is {at_end[-1] if at_end else 'empty'}"
    )


# ---------- Inbox: long-press multi-select ----------

def restart_app_to_inbox(driver):
    """Restart the app (still logged in) and open the inbox. Used to check a
    change was really saved, not just shown on screen."""
    from config.capabilities import APP_PACKAGE
    from pages.login_page import LoginPage
    driver.terminate_app(APP_PACKAGE)
    driver.activate_app(APP_PACKAGE)
    LoginPage(driver).verify_dashboard_loaded()
    ChatPage(driver).open_inbox()
    inbox = InboxPage(driver)
    inbox.wait.until(lambda d: d.find_elements(*inbox.THREAD_TITLE), "Inbox chats did not load")
    return inbox


# Pause between adding and removing a favourite: done back to back, the
# server can finish the "add" after the "remove" and keep the favourite.
SAVE_PAUSE = 4

# TEST CASE CHAT-14: Multi-select two chats: favourite/unfavourite, mute/unmute
def test_inbox_multi_select_favourite_and_mute(chat_home):
    """Long-press two chats, add/remove them as favourites, mute/unmute them.

    The two chats are picked at run time: any chats in the inbox that are not
    already favourites and are not the receiver ("King of ypolo").
    Checks:
    - Long-pressing a chat starts multi-select; tapping a second chat adds it
      (count shows 2, both rows ticked).
    - Favourites adds both to the Favourites strip; existing favourites stay.
    - Selecting them again and tapping Favourites removes only those two;
      existing favourites stay, also after restarting the app.
    - Mute shows the muted icon on both; Mute again removes it.
    - Delete is never tapped.
    """
    ChatPage(chat_home).open_inbox()
    inbox = InboxPage(chat_home)
    existing_favourites = inbox.favourite_names()
    titles = inbox.pick_ordinary_threads(2, never=[FAVOURITE_USER_NAME])
    names = [inbox.short_name(t) for t in titles]
    print(f"\nPicked chats: {titles}")

    try:
        # Multi-select: long-press one, tap the other
        inbox.select_threads(titles)
        assert all(inbox.is_selected(t) for t in titles), "Not all picked chats are ticked"

        # Add to favourites
        inbox.favourite_selected()
        inbox.wait_for_favourites(include=names + existing_favourites)
        time.sleep(SAVE_PAUSE)

        # Remove only them from favourites
        inbox.select_threads(titles)
        inbox.favourite_selected()
        inbox.wait_for_favourites(include=existing_favourites, exclude=names)
        time.sleep(SAVE_PAUSE)

        # The removal is really saved: still gone after restarting the app
        inbox = restart_app_to_inbox(chat_home)
        inbox.wait_for_favourites(include=existing_favourites, exclude=names)

        # Mute, then unmute
        inbox.select_threads(titles)
        inbox.mute_selected()
        inbox.wait_for_muted(titles, muted=True)
        inbox.select_threads(titles)
        inbox.mute_selected()
        inbox.wait_for_muted(titles, muted=False)
    finally:
        # Put things back if a step failed halfway
        if inbox.is_present(inbox.SELECTION_CLOSE):
            inbox.click(inbox.SELECTION_CLOSE)
        leftover = [t for t in titles if inbox.short_name(t) in inbox.favourite_names()]
        if leftover:
            inbox.select_threads(leftover)
            inbox.favourite_selected()
        muted = [t for t in titles if inbox.is_muted(t)]
        if muted:
            inbox.select_threads(muted)
            inbox.mute_selected()


# ---------- Chat Settings (top-right icon in a chat) ----------

def open_ordinary_chat(chat_home):
    """Open any chat that is not a favourite and not the receiver.
    Returns (inbox title, ChatPage)."""
    chat = ChatPage(chat_home)
    chat.open_inbox()
    inbox = InboxPage(chat_home)
    tried = []
    for _ in range(3):
        title = inbox.pick_ordinary_threads(1, never=[FAVOURITE_USER_NAME] + tried)[0]
        inbox.open_thread(title)
        if chat.is_chat_open():
            return title, chat
        tried.append(inbox.short_name(title))  # e.g. a premium paywall
        chat_home.back()
        chat.open_inbox()
    raise AssertionError(f"Could not open any ordinary chat (tried {tried})")


# TEST CASE CHAT-15: Chat Settings: notifications, favourites toggle, report form
def test_chat_settings_notifications_favourites_and_report_form(chat_home):
    """Chat Settings on an ordinary chat (never "King of ypolo").

    Checks:
    - The top-right icon in a chat opens "Chat Settings" for that person.
    - Notifications: switching it off shows "Off"; switching on shows "On".
    - Favourites: the option switches between add and "Remove from
      Favourites", and is switched back; after restarting the app the person
      is a favourite or not exactly as before.
    - Report & Block opens the report form with reasons that can be ticked
      and unticked, and a Submit button. The form is closed without
      submitting (a report goes to moderation about a real person), unless
      POLO_SUBMIT_REPORTS=1 is set.
    """
    title, chat = open_ordinary_chat(chat_home)
    settings = ChatSettingsPage(chat_home)
    person = settings.open()
    print(f"\nChat Settings for: {person} ({title})")
    assert person and not person.lower().startswith("king of ypolo")

    # Notifications off and on (ending as it started)
    start = settings.notifications_state()
    settings.set_notifications(start != "On")
    settings.set_notifications(start == "On")

    # Favourites on and off (ending as it started)
    was_favourite = settings.is_favourite()
    settings.toggle_favourite()
    assert settings.is_favourite() != was_favourite
    time.sleep(SAVE_PAUSE)
    settings.toggle_favourite()
    assert settings.is_favourite() == was_favourite
    time.sleep(SAVE_PAUSE)

    # Report & Block form
    assert settings.open_report_form() == "Report", "Report form did not open"
    assert settings.report_reasons(), "Report form has no reasons"
    assert settings.tick_reason(settings.REPORT_REASON, True), "Reason could not be ticked"
    assert not settings.tick_reason(settings.REPORT_REASON, False), "Reason could not be unticked"
    assert settings.is_present(settings.FORM_SUBMIT), "Submit button missing"
    if SUBMIT_REPORTS:
        settings.submit_report()
    else:
        settings.close_form()

    # The favourite toggle ended where it started, also after a restart
    inbox = restart_app_to_inbox(chat_home)
    is_favourite_now = inbox.short_name(title) in inbox.favourite_names()
    assert is_favourite_now == was_favourite, (
        f"{person} favourite state changed: was {was_favourite}, now {is_favourite_now}"
    )


RUN_BLOCK_TEST = os.environ.get("POLO_RUN_BLOCK_TEST") == "1"


# TEST CASE CHAT-16: Block a user, then unblock from Settings (opt-in: known app bug)
@pytest.mark.skipif(
    not RUN_BLOCK_TEST,
    reason="App bug (27 Nov 2026): Unblock in Settings > Blocked Users is not saved, so each "
           "run would leave a real user blocked. Run with POLO_RUN_BLOCK_TEST=1 to check the fix.",
)
def test_block_then_unblock_from_blocked_users(chat_home):
    """Block an ordinary chat's person, then unblock them from Settings.

    The person is picked at run time (never "King of ypolo" or a favourite):
    blocking hides their chat for good, even after unblocking.
    Checks:
    - Chat Settings -> Block -> reason -> Submit blocks them.
    - Profile -> three dots -> Settings -> Blocked Users lists them.
    - Unblock removes them from Blocked Users, and they are still not
      blocked after restarting the app (the unblock was really saved).
    """
    title, chat = open_ordinary_chat(chat_home)
    settings = ChatSettingsPage(chat_home)
    person = settings.open()
    print(f"\nBlocking: {person} ({title})")
    assert person and not person.lower().startswith("king of ypolo")

    # Block
    settings.block()

    # Profile -> Settings -> Blocked Users
    for _ in range(4):
        if chat.is_present(ProfilePage.PROFILE_TAB):
            break
        chat_home.back()
    profile = ProfilePage(chat_home)
    profile.open()
    profile.open_settings()
    account_settings = SettingsPage(chat_home)
    account_settings.tap_item(account_settings.BLOCKED_USERS)
    profile.wait_for_title("Blocked Users")
    account_settings.wait.until(
        lambda _: any(n.startswith(person) for n in account_settings.blocked_names()),
        f'"{person}" not in Blocked Users',
    )

    # Unblock
    account_settings.unblock(person)

    # Really saved: reopen Blocked Users after restarting the app
    restart_app_to_inbox(chat_home)
    profile = ProfilePage(chat_home)
    profile.open()
    profile.open_settings()
    account_settings.tap_item(account_settings.BLOCKED_USERS)
    profile.wait_for_title("Blocked Users")
    time.sleep(3)  # let the list load
    still_blocked = [n for n in account_settings.blocked_names() if n.startswith(person)]
    assert not still_blocked, f'"{person}" is still blocked after Unblock and an app restart'


# ---------- Receiver's side ----------

# What the tests above send, in the order they run, and how each one should
# look in the receiver's chat: (name, message kind, expected label).
EXPECTED_RECEIVED = [
    ("normal message 'Hi'", "text", r"Hi"),
    ("audio (voice) message", "voice", r"00:0[34]"),
    ("audio call", "call", r".*"),
    ("video call", "call", r".*"),
    ("photo, view once", "view_once", r"Photo"),
    ("photo, view many times", "media", r"Photo"),
    ("video, view once", "view_once", r"Video"),
    ("video, view many times", "media", r"Video"),
    ("location", "location", r".+"),
]


def check_received(messages):
    """Tick off EXPECTED_RECEIVED against the receiver's newest messages.

    The batch starts at the newest "Hi" (the first thing the tests send).
    Items are matched in order; anything not found is reported as missing.
    Returns (received_names, missing_names, batch).
    """
    starts = [i for i, m in enumerate(messages) if m.kind == "text" and m.text == "Hi"]
    batch = messages[starts[-1]:] if starts else messages
    received, missing, pos = [], [], 0
    for name, kind, pattern in EXPECTED_RECEIVED:
        for i in range(pos, len(batch)):
            if batch[i].kind == kind and re.fullmatch(pattern, batch[i].text):
                received.append(name)
                pos = i + 1
                break
        else:
            missing.append(name)
    return received, missing, batch


# TEST CASE CHAT-17: Receiver side: every message and call sent above arrived
def test_receiver_gets_all_messages_and_calls(receiver_driver):
    """Log in as the receiver and check everything above arrived.

    Runs last, after the sender tests. Logs in as the receiver (1111111111,
    "King of ypolo") and opens the chat with the sender ("TestSDKx").

    Checks that these 9 items from this run are in the receiver's chat,
    in the order they were sent:
    - normal message "Hi"
    - audio (voice) message, about 3 seconds
    - audio call entry
    - video call entry
    - photo sent as view once      -> "(1) Photo"
    - photo sent as view many times -> photo thumbnail
    - video sent as view once      -> "(1) Video"
    - video sent as view many times -> video thumbnail
    - location (map with an address)

    Audio and video call entries look the same apart from their icon, so
    they are told apart by order: the first call is the audio call, the
    second the video call.
    """
    chat = ChatPage(receiver_driver)

    # Receiver's Inbox -> chat with the sender
    chat.open_inbox()
    chat.open_favourite_chat(SENDER_NAME_FOR_RECEIVER)
    assert chat.is_chat_open(), f'Chat with "{SENDER_NAME_FOR_RECEIVER}" did not open'
    chat.wait_for_conversation_loaded()

    # Read the newest messages, scrolling up only until this run's "Hi"
    # (the first thing sent), so older runs' identical batches aren't mixed in.
    messages = chat.recent_messages(
        len(EXPECTED_RECEIVED) + 4, stop_at=Message("text", "Hi")
    )
    received, missing, batch = check_received(messages)

    print(f"\nReceived {len(received)}/{len(EXPECTED_RECEIVED)}:")
    for name, *_ in EXPECTED_RECEIVED:
        print(f"  {'OK     ' if name in received else 'MISSING'}  {name}")

    assert not missing, (
        f"Receiver did not get: {', '.join(missing)}. "
        f"Newest messages in the receiver's chat: "
        f"{[f'{m.kind}: {m.text[:20]}' for m in batch]}"
    )
