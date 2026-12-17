"""Summary of a test run, read from the Allure results.

Usage: python scripts/slack_summary.py [ALLURE_RESULTS_DIR] [REPORT_FILE]

Prints the summary and saves it to reports/slack_summary.txt, ready to
paste into Slack. scripts/post_to_slack.py uses the same summary to post
it to the channel.
"""
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RESULTS = ROOT / "reports" / "allure-results"
DEFAULT_REPORT = ROOT / "reports" / "allure-single" / "index.html"
OUTPUT = ROOT / "reports" / "slack_summary.txt"

# Allure: "failed" = a check failed, "broken" = an error (e.g. element not
# found, setup error). Both count as failures here.
FAILED = ("failed", "broken")


def load_results(results_dir):
    results = {}
    for path in Path(results_dir).glob("*-result.json"):
        result = json.loads(path.read_text())
        key = result.get("historyId") or result.get("fullName") or path.name
        # If a test was run more than once, keep its latest result.
        if key not in results or result.get("stop", 0) > results[key].get("stop", 0):
            results[key] = result
    return list(results.values())


def first_line(text, limit=140):
    line = text.strip().splitlines()[0] if (text or "").strip() else ""
    return line if len(line) <= limit else line[: limit - 1] + "…"


def format_duration(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min {seconds} s" if minutes else f"{seconds} s"


def summarize(results_dir=DEFAULT_RESULTS):
    """Counts, timing and failures of a run, or None if there are no results."""
    results = load_results(results_dir)
    if not results:
        return None
    counts = Counter("failed" if r["status"] in FAILED else r["status"] for r in results)
    start = min(r.get("start", 0) for r in results) / 1000
    stop = max(r.get("stop", 0) for r in results) / 1000
    ran = len(results) - counts["skipped"]
    failures = sorted((r for r in results if r["status"] in FAILED), key=lambda r: r.get("name", ""))
    return {
        "total": len(results),
        "passed": counts["passed"],
        "failed": counts["failed"],
        "skipped": counts["skipped"],
        "pass_rate": round(100 * counts["passed"] / ran) if ran else 0,
        "started": datetime.fromtimestamp(start).strftime("%d %b %Y, %H:%M"),
        "runtime": format_duration(stop - start),
        "failures": [
            (r.get("name", ""), first_line(r.get("statusDetails", {}).get("message")))
            for r in failures
        ],
    }


def build_message(summary, report_location):
    if summary is None:
        return "No test results found."
    s = summary
    icon = ":white_check_mark:" if s["failed"] == 0 else ":x:"
    lines = [
        f"{icon} *Polo Android regression*: {s['started']}",
        f"*{s['passed']} passed*, *{s['failed']} failed*, {s['skipped']} skipped, "
        f"{s['total']} total ({s['pass_rate']}% of run tests passed)",
        f"Runtime: {s['runtime']}",
    ]
    if s["failures"]:
        lines += ["", "*Failed:*"]
        lines += [f"• {name}" + (f": _{reason}_" if reason else "") for name, reason in s["failures"]]
    lines += ["", f"Report: {report_location}"]
    return "\n".join(lines)


def main():
    results_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RESULTS
    report = sys.argv[2] if len(sys.argv) > 2 else str(DEFAULT_REPORT)
    message = build_message(summarize(results_dir), report)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(message + "\n")
    print(message)
    print(f"\n(Saved to {OUTPUT})")


if __name__ == "__main__":
    main()
