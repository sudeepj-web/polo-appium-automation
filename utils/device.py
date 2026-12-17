"""Device checks done over adb (things Appium can't see from inside the app)."""
import subprocess

from config.capabilities import APP_PACKAGE, get_android_options

# The launcher entry the tests start the app through. "Hide my app" would
# switch this off (and switch on a disguised entry, MainActivityAlias2).
NORMAL_LAUNCHER_ENTRY = f"{APP_PACKAGE}/.MainActivityAlias1"


def _adb(*args):
    udid = get_android_options().udid
    result = subprocess.run(
        ["adb", "-s", udid, *args], capture_output=True, text=True, timeout=30
    )
    return result.stdout


def polo_launcher_entries():
    """Polo's entries currently shown in the phone's app launcher."""
    output = _adb(
        "shell", "cmd", "package", "query-activities", "--components",
        "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER",
    )
    return [line.strip() for line in output.splitlines() if APP_PACKAGE in line]


def app_is_visible_in_launcher():
    """True while the normal Polo icon is in the launcher (app not hidden)."""
    return NORMAL_LAUNCHER_ENTRY in polo_launcher_entries()


# ---------- Notification banners ----------

HEADS_UP_SETTING = "heads_up_notifications_enabled"


def heads_up_setting():
    """The device's current banner setting: "1", "0", or "null" (not set,
    which means banners are on)."""
    return _adb("shell", "settings", "get", "global", HEADS_UP_SETTING).strip() or "null"


def turn_off_notification_banners():
    """Stop notifications from dropping down over the screen. They still
    arrive (and show in the notification shade); only the banner is off."""
    _adb("shell", "settings", "put", "global", HEADS_UP_SETTING, "0")


def restore_notification_banners(previous):
    """Put the banner setting back to what `heads_up_setting()` returned."""
    if previous == "null":
        _adb("shell", "settings", "delete", "global", HEADS_UP_SETTING)
    else:
        _adb("shell", "settings", "put", "global", HEADS_UP_SETTING, previous)
