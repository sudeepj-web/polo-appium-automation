#!/usr/bin/env bash
# Run the regression suite and build the Allure report.
#
# Usage (from the project folder, emulator and Appium already running):
#   ./scripts/run_regression.sh              # whole suite
#   ./scripts/run_regression.sh -m chat      # any pytest options work
#   POST_TO_SLACK=1 ./scripts/run_regression.sh   # also post results to Slack
#                           (webhook and report link: see scripts/post_to_slack.py)
#
# Produces, in reports/:
#   allure-report/          full report with pass/fail trends across runs
#                           (view it with: allure open reports/allure-report)
#   allure-single/index.html  the same report as ONE file: opens by
#                           double-click, and can be attached in Slack
#   slack_summary.txt       pass/fail summary, ready to paste into Slack
#   run.log                 the console output
#
# Needs the Allure command line once: brew install allure
set -uo pipefail

cd "$(dirname "$0")/.."
RESULTS=reports/allure-results
REPORT=reports/allure-report
SINGLE=reports/allure-single

if ! command -v allure >/dev/null 2>&1; then
  echo "Allure command line not found. Install it once with: brew install allure"
  exit 1
fi
if ! python3 -c "import allure_pytest" >/dev/null 2>&1; then
  echo "The allure-pytest plugin is not installed in this Python ($(command -v python3))."
  echo "Install it with: pip install \"allure-pytest>=2.13,<3\"  (with your .venv active)"
  exit 1
fi

# Fresh results, but keep the trend history from earlier runs.
rm -rf "$RESULTS" reports/failures
mkdir -p "$RESULTS"
if [ -d "$REPORT/history" ]; then
  cp -R "$REPORT/history" "$RESULTS/history"
fi

# Shown on the report's Overview page.
python3 - <<'EOF' > "$RESULTS/environment.properties"
from config.capabilities import APP_PACKAGE, APPIUM_SERVER_URL, get_android_options
o = get_android_options()
print(f"App={APP_PACKAGE}")
print(f"Device={o.device_name} ({o.udid})")
print(f"Platform=Android, {o.automation_name}")
print(f"Appium={APPIUM_SERVER_URL}")
EOF

python3 -m pytest --alluredir="$RESULTS" "$@" 2>&1 | tee reports/run.log
TEST_EXIT=${PIPESTATUS[0]}

# pytest exit codes 2-5 mean the run itself didn't happen properly
# (bad options, no tests collected...): no report to build.
if [ "$TEST_EXIT" -ge 2 ] && ! ls "$RESULTS"/*-result.json >/dev/null 2>&1; then
  echo "pytest did not run any tests (exit code $TEST_EXIT); no report generated."
  exit "$TEST_EXIT"
fi

allure generate "$RESULTS" -o "$REPORT" --clean >/dev/null
allure generate "$RESULTS" -o "$SINGLE" --clean --single-file >/dev/null

echo
python3 scripts/slack_summary.py "$RESULTS" "$PWD/$SINGLE/index.html"

# Post the results to the Slack channel (only when asked, so local runs
# stay quiet): POST_TO_SLACK=1 ./scripts/run_regression.sh
if [ "${POST_TO_SLACK:-0}" = "1" ]; then
  python3 scripts/post_to_slack.py "$RESULTS"
fi

# Open the report in the browser (macOS).
if command -v open >/dev/null 2>&1; then
  open "$SINGLE/index.html"
fi

exit "$TEST_EXIT"
