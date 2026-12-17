import re
import time
import xml.etree.ElementTree as ET
from collections import namedtuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage

APP_ID = "com.polo.dating:id/"
CAMERA_ID = "com.android.camera2:id/"

# One message bubble in the conversation, as seen on screen.
#   kind: "text" | "view_once" (a "(1) Photo/Video" pill) |
#         "media" (photo/video thumbnail, i.e. view many times) |
#         "voice" | "location" | "call"
#   text: the bubble's label ("Hi", "Photo", "Video", "00:03", an address, ...)
Message = namedtuple("Message", "kind text")

# Element that identifies each kind of message bubble.
_MESSAGE_MARKERS = {
    "tvMessage": "text",
    "photoTV": "view_once",
    "voiceMessage": "voice",
    "locationAddress": "location",
    "callContainer": "call",
}


def _text_contains(text):
    """Case-insensitive 'text contains' UiSelector for a visible label."""
    return f'new UiSelector().textMatches("(?i).*{text}.*")'


def _media_option(label):
    """A tile in the media sheet (Take photo / Take video / Gallery / Location).
    The label itself is not clickable; its parent tile is."""
    return (
        AppiumBy.XPATH,
        f'//*[@resource-id="{APP_ID}mediaRV"]/*[.//*[@text="{label}"]]',
    )


class ChatPage(BasePage):
    """Ways into the chat (message) screen, and everything done on it.

    - Dashboard -> first user card -> profile -> Message
    - Inbox -> Favourites section -> a saved user
    - On the chat screen: text, voice message, audio/video call, photo,
      video and location sharing.
    """

    # ---------- Locators ----------

    # Dashboard (Match tab)
    USER_CARD = (AppiumBy.ID, APP_ID + "cardContainer")

    # Inbox
    INBOX_NAVBAR = (AppiumBy.ID, APP_ID + "nav_inbox")
    INBOX_TITLE = (AppiumBy.ID, APP_ID + "inboxTitleTV")

    # Other person's profile page: the "Message" button.
    MESSAGE_BUTTON = (AppiumBy.ID, APP_ID + "messageBtn")
    MESSAGE_BUTTON_SCROLL = (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiScrollable(new UiSelector().scrollable(true))'
        f'.scrollIntoView(new UiSelector().resourceId("{APP_ID}messageBtn"))',
    )

    # Chat screen: header
    AUDIO_CALL_BUTTON = (AppiumBy.ID, APP_ID + "audioCallButton")
    VIDEO_CALL_BUTTON = (AppiumBy.ID, APP_ID + "videoCallButton")

    # Chat screen: messages and input bar
    MESSAGE_LIST = (AppiumBy.ID, APP_ID + "rvMessageList")
    MESSAGE_INPUT = (AppiumBy.ID, APP_ID + "etInputText")
    SEND_BUTTON = (AppiumBy.ID, APP_ID + "ibtnSend")  # text and voice send
    MIC_BUTTON = (AppiumBy.ID, APP_ID + "ibtnVoiceRecorder")
    MEDIA_SHARE_BUTTON = (AppiumBy.ID, APP_ID + "ibtnAdd")

    # Voice recorder panel (opens after tapping the mic)
    RECORD_BUTTON = (AppiumBy.ID, APP_ID + "ibtnRecord")
    STOP_RECORDING_BUTTON = (AppiumBy.ID, APP_ID + "ibtnStop")

    # Media sheet (opens after tapping media share)
    TAKE_PHOTO_OPTION = _media_option("Take photo")
    TAKE_VIDEO_OPTION = _media_option("Take video")
    LOCATION_OPTION = _media_option("Location")

    # "Clicked from camera / Verified badge" popup that sometimes appears
    # in the Take photo flow; the tests tap Okay and continue.
    CAMERA_INFO_POPUP_OKAY = (AppiumBy.ID, APP_ID + "clOkay")

    # Camera app (com.android.camera2)
    CAMERA_SHUTTER = (AppiumBy.ID, CAMERA_ID + "shutter_button")
    CAMERA_DONE = (AppiumBy.ID, CAMERA_ID + "done_button")
    # Hidden while a video is recording, so it shows when recording started.
    CAMERA_OPTIONS_TOGGLE = (AppiumBy.ID, CAMERA_ID + "mode_options_toggle")

    # Photo / video preview before sending
    VIEW_ONCE_INFO_OK = (AppiumBy.ID, APP_ID + "okBTN")  # shown the first time
    VIEW_ONCE_BUTTON = (AppiumBy.ID, APP_ID + "onceBTN")
    VIEW_MANY_TIMES_BUTTON = (AppiumBy.ID, APP_ID + "manyTimesBTN")
    VIDEO_PREVIEW_DURATION = (AppiumBy.ID, APP_ID + "exo_duration")

    # Location picker
    SEND_CURRENT_LOCATION = (AppiumBy.ID, APP_ID + "send_current_location_view")

    # Audio / video call screen
    END_CALL_BUTTON = (AppiumBy.ID, APP_ID + "image_view_end")
    # Android's one-time "Viewing full screen" notice on the video call screen
    FULL_SCREEN_GOT_IT = (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("Got it")',
    )

    # ---------- Getting to the chat screen ----------

    def open_first_user_card(self):
        self.click(self.USER_CARD)

    def click_message_on_profile(self):
        if not self.is_visible_within(self.MESSAGE_BUTTON, 10):
            # Button is further down the profile; scroll it into view.
            try:
                self.driver.find_element(*self.MESSAGE_BUTTON_SCROLL)
            except NoSuchElementException:
                pass
        self.click(self.MESSAGE_BUTTON)

    def open_inbox(self):
        self.click(self.INBOX_NAVBAR)
        self.wait_visible(self.INBOX_TITLE)

    # Inbox parts used to open a chat
    INBOX_ROW_TITLE = (AppiumBy.ID, APP_ID + "tvTitle")
    FAVOURITES_STRIP_ID = APP_ID + "favouritesRV"
    THREAD_LIST_ID = APP_ID + "recyclerView"
    SELECTION_COUNT = (AppiumBy.ID, APP_ID + "selectionCountTV")
    SELECTION_CLOSE = (AppiumBy.ID, APP_ID + "selectionCloseBtn")

    def open_favourite_chat(self, user_name):
        """Open the chat with `user_name`: tap them in the inbox's Favourites
        strip, or on their chat row if they are not in the strip.

        Guards against the inbox's multi-select mode. A tap that the app
        reads as a long-press (or a sideways swipe over the chat rows) ticks
        chats instead of opening one; if that happens, multi-select is
        closed and the tap is tried once more.
        """
        in_strip = (
            AppiumBy.XPATH,
            f'//*[@resource-id="{self.FAVOURITES_STRIP_ID}"]'
            f'//*[contains(translate(@text, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"),'
            f' "{user_name.lower()}")]',
        )
        anywhere = (AppiumBy.ANDROID_UIAUTOMATOR, _text_contains(user_name))

        # Let the inbox load first: looking (and scrolling) too early fails.
        WebDriverWait(self.driver, 30).until(
            lambda d: d.find_elements(*self.INBOX_ROW_TITLE)
            or d.find_elements(AppiumBy.ID, self.FAVOURITES_STRIP_ID),
            "Inbox did not load",
        )

        for attempt in range(2):
            self._close_multi_select()
            if not self.is_visible_within(anywhere, 5):
                self._scroll_inbox_to(user_name)
            target = in_strip if self.is_present(in_strip) else anywhere
            assert self.is_visible_within(target, 5), (
                f'"{user_name}" not found in the inbox (Favourites strip or chat list)'
            )
            self.click(target)
            if self.is_chat_open(timeout=10) or not self.is_present(self.SELECTION_COUNT):
                return  # opened, or something else (e.g. a paywall) for the caller to report
            print(f'\nTapping "{user_name}" started multi-select instead of opening the chat; retrying')
        self._close_multi_select()

    def _close_multi_select(self):
        if self.is_present(self.SELECTION_COUNT):
            self.click(self.SELECTION_CLOSE)
            WebDriverWait(self.driver, 10).until(
                lambda d: not d.find_elements(*self.SELECTION_COUNT),
                "Inbox multi-select did not close",
            )

    def _scroll_inbox_to(self, user_name):
        """Bring `user_name` on screen: scroll the Favourites strip sideways,
        then the chat list down. Each list is scrolled only in its own
        direction (a sideways swipe over the chat rows can tick them)."""
        target = _text_contains(user_name)
        for scrollable in (
            f'new UiScrollable(new UiSelector().resourceId("{self.FAVOURITES_STRIP_ID}"))'
            ".setAsHorizontalList()",
            f'new UiScrollable(new UiSelector().resourceId("{self.THREAD_LIST_ID}"))',
        ):
            try:
                self.driver.find_element(
                    AppiumBy.ANDROID_UIAUTOMATOR, f"{scrollable}.scrollIntoView({target})"
                )
                return
            except NoSuchElementException:
                continue

    def is_chat_open(self, timeout=15):
        return (
            self.is_visible_within(self.MESSAGE_INPUT, timeout)
            and self.is_present(self.MESSAGE_LIST)
        )

    def wait_for_conversation_loaded(self, timeout=20):
        """Wait until the message history has rendered. Taps made before
        that (e.g. on the call button) can be ignored by the app."""
        WebDriverWait(self.driver, timeout, poll_frequency=1).until(
            lambda _: self.visible_messages(),
            "Conversation history did not load",
        )

    # ---------- Reading the conversation ----------

    def visible_messages(self):
        """Message bubbles currently on screen, oldest (top) to newest (bottom)."""
        root = ET.fromstring(self.driver.page_source.encode("utf-8"))
        message_list = next(
            (n for n in root.iter()
             if n.get("resource-id") == APP_ID + "rvMessageList"),
            None,
        )
        if message_list is None:
            return []

        found = []

        def child_text(node, rid):
            for n in node.iter():
                if n.get("resource-id") == APP_ID + rid:
                    return n.get("text", "")
            return ""

        def has_child(node, rid):
            return any(n.get("resource-id") == APP_ID + rid for n in node.iter())

        def walk(node, inside_call):
            rid = node.get("resource-id", "").replace(APP_ID, "")
            kind = _MESSAGE_MARKERS.get(rid)
            if kind == "text" and inside_call:
                kind = None  # the label inside a call-log bubble
            if rid == "contentPanel" and has_child(node, "ivThumbnail"):
                kind = "media"  # photo/video thumbnail (view many times)
            if kind:
                if kind == "media":
                    text = "Video" if has_child(node, "playIcon") else "Photo"
                elif kind == "voice":
                    text = child_text(node, "timelineView")
                elif kind == "call":
                    text = child_text(node, "tvMessage")
                else:
                    text = node.get("text", "")
                bottom = int(re.findall(r"\d+", node.get("bounds", "0"))[-1])
                found.append((bottom, Message(kind, text)))
            if kind == "media":
                return  # the thumbnail's children are not separate messages
            for child in node:
                walk(child, inside_call or kind == "call")

        walk(message_list, False)
        return [m for _, m in sorted(found, key=lambda x: x[0])]

    def scroll_messages(self, direction):
        """Scroll the conversation "up" (older messages) or "down" (newer).
        Returns False once the list can't scroll any further that way."""
        message_list = self.driver.find_element(*self.MESSAGE_LIST)
        can_scroll_more = self.driver.execute_script("mobile: scrollGesture", {
            "elementId": message_list.id,
            "direction": direction,
            "percent": 0.7,
        })
        time.sleep(1)
        return bool(can_scroll_more)

    def recent_messages(self, count, stop_at=None, max_scrolls=10):
        """The newest `count` messages in the chat, oldest first.

        Only a few bubbles fit on screen, so this scrolls up through the
        conversation and stitches the screens together, using the messages
        both screens have in common to line them up.

        `stop_at`: a Message; stop scrolling as soon as it has been read.
        Use it to stay inside the newest batch: older runs sent the very
        same sequence, and stitching across identical batches can misalign.
        """
        collected = self.visible_messages()
        message_list = self.driver.find_element(*self.MESSAGE_LIST)
        stuck = 0
        for _ in range(max_scrolls):
            if len(collected) >= count or stuck >= 3:
                break
            if stop_at is not None and stop_at in collected:
                break
            self.driver.execute_script("mobile: scrollGesture", {
                "elementId": message_list.id,
                "direction": "up",
                "percent": 0.5,
            })
            time.sleep(1)
            older = self.visible_messages()
            # Largest overlap: the end of `older` == the start of `collected`.
            overlap = 0
            for k in range(min(len(older), len(collected)), 0, -1):
                if older[-k:] == collected[:k]:
                    overlap = k
                    break
            new_part = older[:len(older) - overlap]
            if not new_part:
                # Nothing new: older messages may still be loading, or this
                # is the top of the conversation. Give it a few tries.
                stuck += 1
                continue
            stuck = 0
            collected = new_part + collected
        return collected[-count:]

    def wait_for_new_message(self, before, kind, text_pattern=None, timeout=45):
        """Wait until a new message of `kind` is the newest bubble.

        `before` is visible_messages() taken before the action, so an older
        bubble that happens to match is not mistaken for the new one.
        """

        def new_message_arrived(_):
            messages = self.visible_messages()
            if not messages or messages == before:
                return False
            newest = messages[-1]
            if newest.kind != kind:
                return False
            if text_pattern and not re.fullmatch(text_pattern, newest.text):
                return False
            return newest

        return WebDriverWait(self.driver, timeout, poll_frequency=1).until(
            new_message_arrived,
            f"No new {kind} message appeared in the chat",
        )

    # ---------- Text ----------

    def type_message(self, text):
        self.type_text(self.MESSAGE_INPUT, text)

    def tap_send(self):
        self.click(self.SEND_BUTTON)

    def input_text(self):
        return self.wait_visible(self.MESSAGE_INPUT).text

    # ---------- Voice message ----------

    def record_voice_message(self, seconds):
        """Mic -> record -> stop when the timer shows `seconds`.
        Returns the recorder's timer text (e.g. "00:03")."""
        self.click(self.MIC_BUTTON)
        self.click(self.RECORD_BUTTON)
        timer = (
            AppiumBy.XPATH,
            f'//*[@resource-id="{APP_ID}tvTimeline" and @text="00:{seconds:02d}"]',
        )
        self.wait_visible(timer, timeout=seconds + 10)
        self.click(self.STOP_RECORDING_BUTTON)
        return self.driver.find_element(*timer).text

    # ---------- Calls ----------

    def start_audio_call(self):
        self._start_call(self.AUDIO_CALL_BUTTON, "VoiceCallActivity")

    def start_video_call(self):
        self._start_call(self.VIDEO_CALL_BUTTON, "VideoCallActivity")

    def _start_call(self, button, activity):
        """Tap a call button and wait for the call screen. If the app ignored
        the tap (call screen never opened, button still there), tap once more."""
        for attempt in range(2):
            self.click(button)
            if self.is_visible_within(self.FULL_SCREEN_GOT_IT, 2):
                self.click(self.FULL_SCREEN_GOT_IT)
            try:
                WebDriverWait(self.driver, 10).until(
                    lambda d: d.current_activity.endswith(activity)
                )
                break
            except TimeoutException:
                if attempt == 1 or not self.is_present(button):
                    raise TimeoutException(f"{activity} did not open")
        self.wait_visible(self.END_CALL_BUTTON)

    def is_on_call_screen(self):
        return self.is_present(self.END_CALL_BUTTON)

    def end_call(self):
        self.click(self.END_CALL_BUTTON)

    # ---------- Photo / video / location ----------

    def _camera_info_popup_shown(self):
        return self.is_present(self.CAMERA_INFO_POPUP_OKAY)

    def accept_camera_info_popup(self):
        """Tap Okay on the occasional "Clicked from camera / Verified badge"
        popup and wait for it to close."""
        self.click(self.CAMERA_INFO_POPUP_OKAY)
        self.wait.until(
            lambda d: not d.find_elements(*self.CAMERA_INFO_POPUP_OKAY),
            '"Clicked from camera" popup did not close after tapping Okay',
        )

    def open_media_option(self, option_locator, opened_locator=None):
        """Media share button -> tap an option in the sheet.

        The "Clicked from camera" popup can show up before or after the tap.
        Whenever it does, tap Okay and carry on from wherever that lands:
        if the option is already open (e.g. Okay opened the camera), done;
        otherwise open the sheet and tap the option again.
        `opened_locator` is what appears once the option has opened
        (e.g. the camera shutter).
        """
        for _ in range(6):
            if opened_locator is not None and self.is_present(opened_locator):
                return
            if self._camera_info_popup_shown():
                self.accept_camera_info_popup()
                continue
            if not self.is_present(option_locator):
                self.click(self.MEDIA_SHARE_BUTTON)
                self.wait.until(
                    lambda d: d.find_elements(*option_locator)
                    or d.find_elements(*self.CAMERA_INFO_POPUP_OKAY),
                    "Media sheet did not open",
                )
                continue
            if opened_locator is None:
                self._click_when_settled(option_locator)
                return
            # Waits until the option opens or the popup appears; the next
            # loop pass handles either.
            self._tap_option_until_opened(option_locator, opened_locator)

        if opened_locator is not None and self.is_present(opened_locator):
            return
        raise AssertionError(
            "Could not open the media option (popup or sheet kept getting in the way)"
        )

    def _click_when_settled(self, locator):
        """Click once the element stops moving. The media sheet slides up, and
        a tap on a tile mid-animation is ignored by the app."""
        self.click_when_settled(locator)

    def _tap_option_until_opened(self, option_locator, opened_locator):
        """Tap a sheet option and wait for it to open; tap again if the app
        ignored the tap. Returns False if the info popup appeared instead."""
        def opened_or_popup(d):
            return (d.find_elements(*opened_locator)
                    or d.find_elements(*self.CAMERA_INFO_POPUP_OKAY))

        for attempt in range(2):
            self._click_when_settled(option_locator)
            try:
                WebDriverWait(self.driver, 10).until(opened_or_popup)
                return not self._camera_info_popup_shown()
            except TimeoutException:
                if attempt == 1 or not self.is_present(option_locator):
                    raise TimeoutException("Selected media option did not open")
        return False

    def take_photo(self):
        self.open_media_option(self.TAKE_PHOTO_OPTION, self.CAMERA_SHUTTER)
        # Wait until the camera is ready (as take_video does): a shutter tap
        # made while the camera is still starting is ignored, and the Done
        # button never appears.
        self.wait_visible(self.CAMERA_OPTIONS_TOGGLE)
        for attempt in range(2):
            self.click(self.CAMERA_SHUTTER)
            if self.is_visible_within(self.CAMERA_DONE, 10):
                break
            if attempt == 1:
                raise TimeoutException("Camera did not take the photo (no Done button after the shutter)")
            print("\nShutter tap was ignored by the camera; tapping it again")
        self.click(self.CAMERA_DONE)
        # The popup can also appear on returning from the camera.
        self.wait.until(
            lambda d: d.find_elements(*self.VIEW_ONCE_INFO_OK)
            or d.find_elements(*self.VIEW_ONCE_BUTTON)
            or d.find_elements(*self.CAMERA_INFO_POPUP_OKAY),
            "Photo preview did not open after taking the photo",
        )
        if self._camera_info_popup_shown():
            self.accept_camera_info_popup()

    def take_video(self, seconds):
        self.open_media_option(self.TAKE_VIDEO_OPTION, self.CAMERA_SHUTTER)
        self.wait_visible(self.CAMERA_OPTIONS_TOGGLE)  # camera ready
        self.click(self.CAMERA_SHUTTER)                # start recording
        # Time the clip from when recording actually started, not the tap.
        self.wait.until(
            lambda d: not d.find_elements(*self.CAMERA_OPTIONS_TOGGLE),
            "Video recording did not start",
        )
        time.sleep(seconds + 0.5)                      # the clip length itself
        self.click(self.CAMERA_SHUTTER)                # stop recording
        self.click(self.CAMERA_DONE)

    def wait_for_media_preview(self):
        """Wait for the send-preview, closing the one-time "View once" info."""
        self.wait.until(
            lambda d: d.find_elements(*self.VIEW_ONCE_INFO_OK)
            or d.find_elements(*self.VIEW_ONCE_BUTTON),
            "Photo/video preview did not open",
        )
        if self.is_present(self.VIEW_ONCE_INFO_OK):
            self.click(self.VIEW_ONCE_INFO_OK)
        self.wait_visible(self.VIEW_ONCE_BUTTON)

    def video_preview_duration(self):
        """Clip length shown in the preview player, or None if the player
        controls have already auto-hidden."""
        elements = self.driver.find_elements(*self.VIDEO_PREVIEW_DURATION)
        return elements[0].get_attribute("text") if elements else None

    def send_media(self, view_once):
        """Tap "View once" or "View many time" and wait for the preview to
        close. If the app ignored the tap (preview still open), tap again."""
        button = self.VIEW_ONCE_BUTTON if view_once else self.VIEW_MANY_TIMES_BUTTON
        for attempt in range(2):
            self._click_when_settled(button)
            try:
                WebDriverWait(self.driver, 10).until(
                    lambda d: not d.find_elements(*button)
                )
                return
            except TimeoutException:
                if attempt == 1:
                    raise TimeoutException(
                        "Preview stayed open after tapping the send button"
                    )

    def share_current_location(self):
        self.open_media_option(self.LOCATION_OPTION, self.SEND_CURRENT_LOCATION)
        self.click(self.SEND_CURRENT_LOCATION)
