# Polo Appium Automation

Automated regression suite for the Polo Android app (`com.polo.dating`), written
in Python with pytest and Appium (UiAutomator2). It covers login, home, chat
and profile flows: 43 tests in total.

## Project layout

| Folder / file | What it holds |
|---|---|
| `tests/` | The test files: `test_login.py`, `test_home_page.py`, `test_chat_page.py`, `test_profile_page.py` |
| `pages/` | Page objects: one class per app screen, with the locators and actions the tests use |
| `config/capabilities.py` | Appium server URL and device/app settings |
| `config/test_data.py` | Company test accounts used by the suite |
| `utils/device.py` | Device checks over `adb` |
| `scripts/run_regression.sh` | Runs the suite and builds the Allure report |
| `scripts/post_to_slack.py`, `scripts/slack_summary.py` | Optional Slack summary of a run |
| `conftest.py` | pytest fixtures (Appium session setup, failure capture) |

## Requirements

- Python 3.12
- Node.js and Appium 2 with the UiAutomator2 driver
- Android SDK platform tools (`adb`) and an Android emulator or device
  (configured in `config/capabilities.py`, currently `emulator-5554`)
- Allure command line, for the HTML report

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

npm install -g appium
appium driver install uiautomator2
```

Optional, only for posting results to Slack: create a `.env` file in the
project folder with `SLACK_WEBHOOK_URL=<webhook>` (see `scripts/post_to_slack.py`).
`.env` is not committed.

## Running

Start the emulator and the Appium server (`appium`, default `http://127.0.0.1:4723`), then:

```bash
./scripts/run_regression.sh             # whole suite + Allure report in reports/
./scripts/run_regression.sh -m chat     # only one area (login, chat, home, profile)
python3 -m pytest                       # plain pytest run, no report
POST_TO_SLACK=1 ./scripts/run_regression.sh   # also post the results to Slack
```

Reports are written to `reports/`, which is generated on each run and not committed.
