#!/usr/bin/env bash
# Runs the three JMeter load scenarios in NON-GUI mode against a freshly started NexusTrade backend
# (default bcrypt cost, new SQLite database), builds the HTML dashboards and checks the SLA.
#
#   ./scripts/run.sh                      full run
#   LT_SCALE=smoke ./scripts/run.sh       tiny run (a few users) to check the plans work
#   BASE_URL=http://host:port ./scripts/run.sh   test an already running instance instead
#   APP_PYTHON=python3.12 ./scripts/run.sh
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
RES="${RESULTS_DIR:-$HERE/results}"
PY="${APP_PYTHON:-python3}"

# project-local tool chain, if present (tools/env.sh puts JDK 17 + JMeter on the PATH)
[ -f "$ROOT/../tools/env.sh" ] && source "$ROOT/../tools/env.sh"
command -v jmeter >/dev/null || { echo "jmeter not found on PATH (set JMETER_HOME or source tools/env.sh)"; exit 2; }

if [ "${LT_SCALE:-full}" = "smoke" ]; then
  A1="-Jusers=3 -Jramp=1 -Jloops=2";   A2="-Jusers=3 -Jramp=1 -Jloops=2";   A3="-Jusers=5 -Jramp=1 -Jloops=2"
else
  A1="${LT01_ARGS:--Jusers=20 -Jramp=10 -Jloops=10}"        # 20 users x 10 iterations x 2 requests
  A2="${LT02_ARGS:--Jusers=20 -Jramp=10 -Jloops=10}"        # 20 users x 10 iterations x 6 requests (+ register)
  A3="${LT03_ARGS:--Jusers=50 -Jramp=10 -Jloops=20}"        # 50 users x 20 iterations x 8 requests
fi

BACKEND_PID=""; TMP=""
cleanup() { [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null; [ -n "$TMP" ] && rm -rf "$TMP"; }
trap cleanup EXIT

if [ -z "${BASE_URL:-}" ]; then
  [ -f "$ROOT/frontend/dist/index.html" ] || (cd "$ROOT/frontend" && npm install --no-audit --no-fund && npm run build)
  PORT=$($PY -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
  TMP=$(mktemp -d)
  # NOTE: default bcrypt cost (12) on purpose - the login numbers must reflect production-like hashing
  (cd "$ROOT" && DATABASE_URL="sqlite:///$TMP/load.db" NEXUS_JWT_SECRET="load-test-secret-0123456789abcdef" \
     exec $PY -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --log-level warning) >"$TMP/backend.log" 2>&1 &
  BACKEND_PID=$!
  HOST=127.0.0.1
  for _ in $(seq 1 100); do curl -sf "http://$HOST:$PORT/health" >/dev/null && break; sleep 0.4; done
  curl -sf "http://$HOST:$PORT/health" >/dev/null || { echo "backend did not start:"; cat "$TMP/backend.log"; exit 2; }
  echo "Backend up on http://$HOST:$PORT (fresh database)"
else
  HOST=$(echo "$BASE_URL" | sed -E 's#https?://([^:/]+).*#\1#'); PORT=$(echo "$BASE_URL" | sed -E 's#.*:([0-9]+).*#\1#')
  echo "Testing the running instance at $BASE_URL"
fi

rm -rf "$RES"; mkdir -p "$RES"
RC=0
run_plan() {  # $1 = plan id, $2 = extra args
  echo; echo "=== $1 ($2) ==="
  jmeter -n -t "$HERE/plans/$1.jmx" -l "$RES/$1.jtl" -j "$RES/$1-jmeter.log" -e -o "$RES/$1-dashboard" \
         -Jhost="$HOST" -Jport="$PORT" -Jjmeter.save.saveservice.output_format=csv $2 2>&1 | grep -E "summary|Tidying|end of run|Err:" 
}
run_plan LT-01_login_load           "$A1"
run_plan LT-02_order_placement_load "$A2"
run_plan LT-03_market_data_read_load "$A3"

echo; echo "=== post-load integrity (is the engine still correct?) ==="
python3 "$HERE/scripts/post_load_integrity.py" "$HOST" "$PORT" | tee "$RES/integrity.txt" || RC=$?
echo; python3 "$HERE/scripts/check_sla.py" "$RES" || RC=$?
echo; echo "Dashboards: $RES/LT-0*-dashboard/index.html   Summary: $RES/SUMMARY.md"
exit $RC
