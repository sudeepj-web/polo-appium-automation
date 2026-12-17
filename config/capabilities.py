from appium.options.android import UiAutomator2Options

APPIUM_SERVER_URL = "http://127.0.0.1:4723"
APP_PACKAGE = "com.polo.dating"


def get_android_options(fresh_app=False):
    """Build UiAutomator2 options.

    fresh_app=False keeps app data (stays logged in between tests).
    fresh_app=True clears app data before the session, so the app starts
    logged out on the login screen.
    """
    options = UiAutomator2Options()

    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"

    options.device_name = "Pixel_10_Pro_XL"
    options.udid = "emulator-5554"

    options.app_package = APP_PACKAGE
    options.app_activity = "com.polo.dating/.MainActivityAlias1"

    options.no_reset = not fresh_app
    options.set_capability("appium:forceAppLaunch", True)
    options.set_capability("appium:autoGrantPermissions", True)
    options.set_capability("appium:newCommandTimeout", 120)

    # The app has live-updating lists/animations, so UiAutomator rarely
    # reports "idle". Don't block every command on it; the page objects use
    # explicit waits instead.
    options.set_capability("appium:settings[waitForIdleTimeout]", 0)

    return options

