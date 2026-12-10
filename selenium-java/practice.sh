#!/usr/bin/env bash
# Runs ONE test class without touching the real reports of the full suite.
#   ./practice.sh TC04                         one exam test case: TC01 ... TC06 (any case), headless
#   ./practice.sh TC04 headed                  same, with a visible browser
#   ./practice.sh TC04SearchEmployeeTest       or the full class name; any class of the suite works
# Output goes to target/practice-*/ (the Extent report is target/practice-report/ExtentReport.html).
set -euo pipefail
cd "$(dirname "$0")"
[ -f ../../tools/env.sh ] && source ../../tools/env.sh        # project-local JDK + Maven, if present
CLASS="${1:?usage: ./practice.sh <TC01..TC06 | ClassName> [headed]}"
# Short name: TC04 -> the one class in src/test/java/com/nexustrade/tests/ whose file name starts with TC04
if [[ "$CLASS" =~ ^[Tt][Cc][0-9][0-9]$ ]]; then
  SHORT="$(printf '%s' "$CLASS" | tr 'a-z' 'A-Z')"; FOUND=""
  for f in src/test/java/com/nexustrade/tests/"$SHORT"*.java; do [ -e "$f" ] && FOUND="$(basename "$f" .java)"; done
  [ -n "$FOUND" ] || { echo "No test class starts with $SHORT (use TC01 ... TC06 or a full class name)" >&2; exit 2; }
  CLASS="$FOUND"
fi
HEADLESS=true; [ "${2:-}" = "headed" ] && HEADLESS=false
mvn -B test -Dtest="$CLASS" -Dheadless="$HEADLESS" \
    -Dreport.dir=target/practice-report -Dresults.dir=target/practice-results -Dlog.dir=target/practice-logs "${@:3}"
echo; echo "Report: $(pwd)/target/practice-report/ExtentReport.html   Log: $(pwd)/target/practice-logs/nexustrade-selenium.log"
