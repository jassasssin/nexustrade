# JMeter load-test summary

| Scenario | Samples | Errors | Avg ms | p95 ms | p99 ms | Max ms | Req/s | SLA (err% / p95) | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| LT-01_login_load | 1000 | 680 (68.0%) | 13836.4 | 20002 | 20003 | 20010 | 4.7 | ≤1.0% / ≤1500 ms | **FAIL** |
| LT-02_order_placement_load | 6100 | 6100 (100.0%) | 5400.6 | 20003 | 20004 | 20012 | 17.9 | ≤1.0% / ≤1000 ms | **FAIL** |
| LT-03_market_data_read_load | 48000 | 0 (0.0%) | 2.0 | 5 | 14 | 25 | 1768.7 | ≤1.0% / ≤500 ms | **PASS** |

### Failures in LT-01_login_load

- 328× POST /auth/login (valid credentials) -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 352× POST /auth/login (wrong password) -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 

**LT-01_login_load missed its SLA:** error rate 68.0% > 1.0%; p95 20002 ms > 1500 ms

### Failures in LT-02_order_placement_load

- 100× POST /auth/register (new trader per virtual user) -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 300× POST /orders - MARKET BUY 1 AAPL -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 300× POST /orders - MARKET SELL 1 AAPL -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 300× POST /orders - LIMIT BUY 1 @ 150 (rests in the book) -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 200× DELETE /orders/{id} - cancel the resting order -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 200× GET /orders - my order history -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 200× GET /users/me/balance -> HTTP Non HTTP response code: java.net.SocketTimeoutException: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: 
- 800× DELETE /orders/{id} - cancel the resting order -> HTTP 401: Test failed: code expected to equal /

****** received  : [[[401]]]

****** comparison: [[[200]]]

/
- 800× GET /orders - my order history -> HTTP 401: Test failed: code expected to equal /

****** received  : [[[401]]]

****** comparison: [[[200]]]

/
- 800× GET /users/me/balance -> HTTP 401: Test failed: code expected to equal /

****** received  : [[[401]]]

****** comparison: [[[200]]]

/
- 700× POST /orders - MARKET BUY 1 AAPL -> HTTP 401: Test failed: code expected to equal /

****** received  : [[[4]]]01

****** comparison: [[[2]]]01

/
- 700× POST /orders - MARKET SELL 1 AAPL -> HTTP 401: Test failed: code expected to equal /

****** received  : [[[4]]]01

****** comparison: [[[2]]]01

/
- 700× POST /orders - LIMIT BUY 1 @ 150 (rests in the book) -> HTTP 401: Test failed: code expected to equal /

****** received  : [[[4]]]01

****** comparison: [[[2]]]01

/

**LT-02_order_placement_load missed its SLA:** error rate 100.0% > 1.0%; p95 20003 ms > 1000 ms
