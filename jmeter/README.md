# JMeter — three load-test scenarios

Deliverable **3**. Three `.jmx` plans (open them in the JMeter GUI to read or edit; they run **non-GUI** for real measurements).

| Plan | Scenario | Default load | What every request asserts |
|---|---|---|---|
| `plans/LT-01_login_load.jmx` | Users signing in: valid credentials **and** wrong password | 20 users × 10 iterations (400 requests) | valid → HTTP 200, `access_token` present, role = trader; invalid → HTTP 401 with the generic message |
| `plans/LT-02_order_placement_load.jmx` | **Each virtual user registers its own account**, then loops: market BUY, market SELL, rest a limit order, **cancel** it, read order history + balance | 20 users × 10 iterations (1,220 requests) | 201 / `side` / `status` OPEN → CANCELLED / balance field; the token is extracted from the sign-up response and chained into every later request |
| `plans/LT-03_market_data_read_load.jmx` | Many viewers polling 8 public market-data endpoints (incl. an unknown symbol → 404) | 50 users × 20 iterations (8,000 requests) | 200 + key JSON fields (best bid/ask, last price …) |

All plans: a random think time (50–150 ms), a hard per-request duration cap, parameters as JMeter properties
(`-Jhost -Jport -Jusers -Jramp -Jloops -Jthink`).

## Run

```bash
cd jmeter
./scripts/run.sh                    # fresh backend on a free port -> 3 plans (non-GUI) -> HTML dashboards -> integrity check -> SLA check
LT_SCALE=smoke ./scripts/run.sh     # 3-5 users, to check the plans themselves
BASE_URL=http://127.0.0.1:8000 ./scripts/run.sh     # an already running instance
# heavier "stress" configuration:
LT01_ARGS="-Jusers=100 -Jramp=10 -Jloops=5" LT02_ARGS="-Jusers=100 -Jramp=10 -Jloops=10" LT03_ARGS="-Jusers=300 -Jramp=10 -Jloops=20" \
  RESULTS_DIR="$PWD/results-stress" ./scripts/run.sh
```

Needs JMeter 5.6 and a JDK on the PATH (`jmeter -v`), plus Python 3 with the app's requirements. The backend is started with the
**production bcrypt cost (12)** on purpose, so the login numbers are realistic.
`python3 tools/generate_plans.py` regenerates the three `.jmx` files.

## Output

* `results/LT-0x_*-dashboard/index.html` — JMeter's standard HTML dashboard (percentiles, throughput, response-time-over-time, errors).
* `results/*.jtl` — raw samples; `results/SUMMARY.md` and `results/jmeter-results.json` — the computed statistics and the SLA verdict.
* `results/integrity.txt` — **post-load integrity check**: after the load, is every order book still uncrossed (best bid < best ask)?
  A load test that only measures speed can miss a system that is fast *and wrong*.

## Pass criteria (`sla.json`, fixed *before* measuring)

| Scenario | max error rate | p95 |
|---|---|---|
| LT-01 login | 1 % | ≤ 1,500 ms |
| LT-02 order placement | 1 % | ≤ 1,000 ms |
| LT-03 market data | 1 % | ≤ 500 ms |

## Results (this machine: 10-core laptop, JMeter + app on the same box, one uvicorn worker, SQLite)

**Default load — all three pass, 9,620 requests, 0 errors, books uncrossed afterwards**

| Scenario | Samples | Errors | Avg ms | p95 ms | p99 ms | Req/s |
|---|---:|---:|---:|---:|---:|---:|
| LT-01 login | 400 | 0 | 209.6 | 242 | 269 | 26.2 |
| LT-02 order placement | 1,220 | 0 | 8.7 | 16 | 200 | 73.8 |
| LT-03 market data | 8,000 | 0 | 1.9 | 5 | 7 | 299.5 |

**Stress (3–5× the load) — before and after the fix of defect DEF-001**

| Scenario (users) | BEFORE the fix | AFTER the fix |
|---|---|---|
| LT-01 login (100) | **68 % errors**, avg 13.8 s, 4.7 req/s | 0 errors, avg 1.37 s, p95 2,035 ms, 41 req/s |
| LT-02 order placement (100) | **100 % errors** (6,100 of 6,100 timed out) | 0 errors, avg 29 ms, 339 req/s |
| LT-03 market data (300) | 0 errors | 0 errors, avg 2.1 ms, 1,763 req/s |

* **The stress run found a real defect (DEF-001):** a burst of ~40+ simultaneous requests deadlocked the database connection pool — HTTP 500s
  and 30–60 s stalls. The root cause, two failed fix attempts (both *measured*), the final fix (admission control in `get_db`) and the retest are in
  [`../deliverables/Defect_Report.md`](../deliverables/Defect_Report.md); raw evidence in `../deliverables/evidence/DEF-001-connection-pool-deadlock/`.
* LT-01 at 100 users still **misses its p95 target** (2,035 ms > 1,500 ms) with zero errors. That is a capacity limit, not a bug: bcrypt cost 12
  caps this machine at ~41 logins/s. The SLA gates the default load; the stress run is informational.
* These numbers describe *relative* behaviour and correct failure modes on a laptop — not production capacity.

## Two JMeter traps this project hit (both fixed in the plans)

1. **Timers are scoped, not positional.** A think-time timer delays *every* sampler in its scope. Eight timers in LT-03 meant every request waited the sum
   (~0.8 s), so the first run reported 58 req/s instead of ~300 — the load was understated ~8×. Each thread group now has exactly one timer.
2. **4xx counts as a failure.** The HTTP sampler marks every 4xx/5xx as failed, so the deliberate negative checks (wrong password → 401, unknown symbol → 404)
   showed a false 50 % error rate. Those assertions use *Ignore Status*, so "got exactly the expected 401" is a pass.
