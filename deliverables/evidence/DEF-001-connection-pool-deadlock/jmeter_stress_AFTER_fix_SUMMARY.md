# JMeter load-test summary

| Scenario | Samples | Errors | Avg ms | p95 ms | p99 ms | Max ms | Req/s | SLA (err% / p95) | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| LT-01_login_load | 1000 | 0 (0.0%) | 1373.5 | 2035 | 2383 | 2654 | 41.1 | ≤1.0% / ≤1500 ms | **FAIL** |
| LT-02_order_placement_load | 6100 | 0 (0.0%) | 29.0 | 142 | 336 | 1423 | 338.8 | ≤1.0% / ≤1000 ms | **PASS** |
| LT-03_market_data_read_load | 48000 | 0 (0.0%) | 2.1 | 5 | 14 | 38 | 1762.6 | ≤1.0% / ≤500 ms | **PASS** |

**LT-01_login_load missed its SLA:** p95 2035 ms > 1500 ms
