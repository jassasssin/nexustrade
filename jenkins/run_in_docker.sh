#!/usr/bin/env bash
# Builds the Jenkins image, starts Jenkins in Docker, creates the 'nexustrade' pipeline job from the Jenkinsfile,
# runs it, and stores console log + stage summary + artifacts in jenkins/last-run/.
#
#   ./jenkins/run_in_docker.sh               run the pipeline once, then leave Jenkins up at http://localhost:8085
#   (the optional JMeter stress stage: open the job in Jenkins -> 'Build with Parameters' -> tick RUN_STRESS)
#   JENKINS_PORT=9090 STOP_AFTER=1 ./jenkins/run_in_docker.sh
#
# The job builds a *snapshot* of this working tree (copied into a throw-away git repo mounted read-only),
# so the real repository and its history are never touched.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
PORT="${JENKINS_PORT:-8085}"
NAME=nexustrade-jenkins
IMAGE=nexustrade-jenkins
OUT="$HERE/last-run"
URL="http://localhost:$PORT"
SNAP="$(mktemp -d)/repo"

echo "== 1/6  building image $IMAGE (first build downloads ~1 GB, a few minutes)"
docker build -q -t "$IMAGE" "$HERE" >/dev/null && echo "   image ready"

echo "== 2/6  snapshotting the working tree into a throw-away git repo"
mkdir -p "$SNAP"
rsync -a --exclude '.git' --exclude 'node_modules' --exclude '.venv' --exclude '__pycache__' --exclude '*.db*' \
      --exclude 'frontend/dist' --exclude 'selenium-java/target' --exclude 'tests_selenium/reports' \
      --exclude 'cypress/reports' --exclude 'cypress/screenshots' --exclude 'cypress/videos' --exclude 'cypress/logs' \
      --exclude 'jmeter/results' --exclude 'jmeter/results-stress' --exclude 'jmeter/results-stress-BEFORE-fix' \
      --exclude 'jenkins/last-run' "$ROOT/" "$SNAP/"
( cd "$SNAP" && git init -q -b main && git add -A && git -c user.name=snapshot -c user.email=snapshot@localhost commit -q -m "NexusTrade working-tree snapshot" )
echo "   $(cd "$SNAP" && git rev-parse --short HEAD) - $(cd "$SNAP" && git ls-files | wc -l | tr -d ' ') files"

echo "== 3/6  starting Jenkins on $URL"
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" --shm-size=1g -p "$PORT:8080" -v "$SNAP:/repo:ro" "$IMAGE" >/dev/null
for _ in $(seq 1 120); do curl -sf "$URL/api/json" >/dev/null 2>&1 && break; sleep 2; done
curl -sf "$URL/api/json" >/dev/null || { echo "Jenkins did not start"; docker logs --tail 30 "$NAME"; exit 1; }
echo "   Jenkins is up"

echo "== 4/6  creating the pipeline job from jenkins/job-config.xml"
JAR="$(mktemp)"
crumb() { curl -s -c "$JAR" -b "$JAR" "$URL/crumbIssuer/api/xml?xpath=concat(//crumbRequestField,\":\",//crumb)"; }
curl -sf -b "$JAR" -c "$JAR" -H "$(crumb)" -H "Content-Type: application/xml" --data-binary @"$HERE/job-config.xml" "$URL/createItem?name=nexustrade" >/dev/null
echo "   job 'nexustrade' created"

echo "== 5/6  running the pipeline (Ctrl-C leaves it running; follow it at $URL/job/nexustrade/)"
curl -sf -b "$JAR" -c "$JAR" -H "$(crumb)" -X POST "$URL/job/nexustrade/build" >/dev/null
json() { python3 -c "import sys, json; d = json.load(sys.stdin); print($1)" 2>/dev/null; }   # tiny JSON helper (stdlib only)
N=""; START=$SECONDS
until [ -n "$N" ]; do                                   # the build appears a few seconds after it is queued
  N=$(curl -sg "$URL/job/nexustrade/lastBuild/api/json?tree=number" | json 'd["number"]' || true)
  [ -n "$N" ] || { [ $((SECONDS - START)) -lt 180 ] || { echo "the build never started"; exit 1; }; sleep 2; }
done
echo "   build #$N started"
STATUS="RUNNING"
while [ "$STATUS" = "RUNNING" ]; do
  [ $((SECONDS - START)) -lt 3600 ] || { echo "gave up after 60 minutes"; exit 1; }
  STATUS=$(curl -sg "$URL/job/nexustrade/$N/api/json?tree=building,result" | json '"RUNNING" if d["building"] else d["result"]' || echo RUNNING)
  [ "$STATUS" = "RUNNING" ] && sleep 10
done

echo "== 6/6  collecting results -> $OUT"
rm -rf "$OUT"; mkdir -p "$OUT"
curl -s "$URL/job/nexustrade/$N/consoleText" > "$OUT/console.txt"
curl -s "$URL/job/nexustrade/$N/wfapi/describe" | python3 -c '
import sys, json
d = json.load(sys.stdin)
print("Build #%s: %s   total %.0fs" % (d["name"].lstrip("#"), d["status"], d["durationMillis"] / 1000))
for s in d["stages"]:
    print("  %-12s %7.1fs  %s" % (s["status"], s["durationMillis"] / 1000, s["name"]))' | tee "$OUT/stages.txt"
curl -s -o "$OUT/artifacts.zip" "$URL/job/nexustrade/$N/artifact/*zip*/archive.zip" || true
echo "Result: $STATUS   (console: $OUT/console.txt, artifacts: $OUT/artifacts.zip)"
if [ "${STOP_AFTER:-}" = "1" ]; then docker rm -f "$NAME" >/dev/null; echo "Jenkins stopped."; else echo "Jenkins still running at $URL (docker rm -f $NAME to stop)"; fi
[ "$STATUS" = "SUCCESS" ]
