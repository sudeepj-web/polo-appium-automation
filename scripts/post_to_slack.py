"""Post a test run's results to the Slack channel.

Usage:
  python scripts/post_to_slack.py [ALLURE_RESULTS_DIR]   # post the latest run
  python scripts/post_to_slack.py --test                 # check the webhook works

Settings (environment variables, or a .env file in the project folder):
  SLACK_WEBHOOK_URL   the channel's incoming webhook (keep it secret; .env
                      is not to be committed)
  REPORT_URL          link to the published Allure report. Until the report
                      is hosted somewhere, leave it unset: the message then
                      says the report is on the machine that ran the tests.

run_regression.sh calls this only when POST_TO_SLACK=1, so everyday local
runs don't post to the channel. Posting problems are printed but never fail
the test run.
"""
import os
import socket
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slack_summary import DEFAULT_RESULTS, ROOT, summarize  # noqa: E402

MAX_FAILURES_LISTED = 15


def blocks_for(summary, report_url):
    s = summary
    icon = ":white_check_mark:" if s["failed"] == 0 else ":x:"
    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": (
            f"{icon} *Polo Android regression*: {s['started']}\n"
            f"*{s['passed']} passed* · *{s['failed']} failed* · {s['skipped']} skipped · "
            f"{s['total']} total ({s['pass_rate']}% passed)\n"
            f":stopwatch: Runtime: *{s['runtime']}*"
        )}},
    ]
    if s["failures"]:
        listed = s["failures"][:MAX_FAILURES_LISTED]
        lines = [f"• {name}" + (f": _{reason}_" if reason else "") for name, reason in listed]
        if len(s["failures"]) > len(listed):
            lines.append(f"…and {len(s['failures']) - len(listed)} more (see the report)")
        text = "*Failed:*\n" + "\n".join(lines)
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": text[:2900]}})
    if report_url:
        blocks.append({"type": "actions", "elements": [{
            "type": "button", "style": "primary",
            "text": {"type": "plain_text", "text": "Open Allure report"},
            "url": report_url,
        }]})
    else:
        blocks.append({"type": "context", "elements": [{"type": "mrkdwn", "text": (
            f"Allure report: on {socket.gethostname()}, reports/allure-single/index.html"
        )}]})
    return blocks


def fallback_text(summary):
    s = summary
    return (f"Polo Android regression: {s['passed']} passed, {s['failed']} failed, "
            f"{s['skipped']} skipped, runtime {s['runtime']}")


def post(webhook, payload):
    response = requests.post(webhook, json=payload, timeout=20)
    if response.status_code != 200:
        raise RuntimeError(f"Slack answered {response.status_code}: {response.text[:200]}")


def main():
    load_dotenv(ROOT / ".env")
    webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if not webhook:
        print("[slack] SLACK_WEBHOOK_URL is not set (environment or .env): not posting.")
        return

    try:
        if "--test" in sys.argv:
            post(webhook, {"text": ":wave: Polo regression bot is connected to this channel."})
            print("[slack] Test message posted.")
            return

        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        summary = summarize(Path(args[0]) if args else DEFAULT_RESULTS)
        if summary is None:
            print("[slack] No test results found: not posting.")
            return
        report_url = os.environ.get("REPORT_URL", "").strip()
        post(webhook, {"text": fallback_text(summary), "blocks": blocks_for(summary, report_url)})
        print("[slack] Results posted to the channel.")
    except Exception as exc:  # never fail the run because of Slack
        print(f"[slack] Could not post to Slack: {exc}")


if __name__ == "__main__":
    main()
