# STQA deliverables — index

Every item of the guideline, where it is, and what the latest run showed. Application under test: **NexusTrade** (see `../README.md`).

| # | Deliverable | Where | Latest result |
|---|---|---|---|
| 1 | **POM framework, 6 critical scenarios, Selenium** | [`../selenium-java/`](../selenium-java/README.md) (Java · TestNG · Page Objects) — and the earlier Python suite [`../tests_selenium/`](../tests_selenium/README.md) | Java **20/20**, Python **43/43** (both cover the same six scenarios) |
| 2 | **1 scenario in Cypress** | [`../cypress/`](../cypress/README.md) — trader journey `CYP-01` | **1/1**, report + 4 screenshots + video |
| 3 | **3 JMeter load scenarios** | [`../jmeter/`](../jmeter/README.md) — `LT-01` login, `LT-02` order placement, `LT-03` market data | default load **3/3 pass**, 9,620 requests, 0 errors; stress run found **DEF-001** |
| 4 | **Extent reports** | `reports/1-selenium-java/extent-report/ExtentReport.html` | one node per test: steps, expected result, requirement tags, screenshot |
| 5 | **Screenshots + logging** | Java: `reports/1-selenium-java/extent-report/screenshots/` and `…/logs/nexustrade-selenium.log` (Log4j2) · Cypress: `reports/2-cypress/screenshots`, `videos`, `logs` | a screenshot after **every** test, a log line for every click/type/step |
| 6 | **Defect report** | [`Defect_Report.xlsx`](Defect_Report.xlsx) · [`Defect_Report.md`](Defect_Report.md) | 6 defects: 5 fixed & re-tested, 1 open — each with steps, root cause, fix, retest and evidence files |
| 7 | **Traceability matrix** | [`Traceability_Matrix.xlsx`](Traceability_Matrix.xlsx) · [`Traceability_Matrix.md`](Traceability_Matrix.md) | 19 requirements ↔ the 6 exam scenarios ↔ scripts ↔ results ↔ defects; generated from the real result files |
| 8 | **Jenkins pipeline** | [`../Jenkinsfile`](../Jenkinsfile) + [`../jenkins/`](../jenkins/README.md) (Docker image, job, one-command runner) | **run for real in Docker: all stages green** |

**Generated reports are not stored in git.** `reports/` is rebuilt by the test runs: run the suites, then `python3 deliverables/tools/collect_reports.py` copies the final reports into `deliverables/reports/`.

## Folder contents

```
deliverables/
  Defect_Report.xlsx / .md           deliverable 6
  Traceability_Matrix.xlsx / .md     deliverable 7
  reports/                           final HTML reports, screenshots, logs, videos (copied from the tools' build folders)
    1-selenium-java/  1b-selenium-python/  2-cypress/  3-jmeter/{default-load, stress-AFTER-fix, stress-BEFORE-fix}
  evidence/                          raw proof behind the defect report
    v1-defects/                        the original project's defects reproduced (DEF-002 … DEF-005)
    v2-retest/                         the same scenarios on the fixed code
    DEF-001-connection-pool-deadlock/  burst runs, thread dump + pool monitor, JMeter before/after
    open-issues/                       DEF-006 probe
    backend-suites.json                recorded run of the six backend suites
  tools/                             everything that produced the above - re-runnable
```

## Re-create the deliverables

```bash
python3 deliverables/tools/run_backend_suites.py        # backend suites -> evidence/backend-suites.json
# run the UI / load suites (see each folder's README), then:
python3 deliverables/tools/build_deliverables.py        # Defect_Report + Traceability_Matrix from the real result files (needs openpyxl)
python3 deliverables/tools/collect_reports.py           # copy the final reports into deliverables/reports/
python3 deliverables/tools/retest_v1_defects_on_v2.py   # before/after check of defects DEF-002 .. DEF-005
```

## What the testing found

* **DEF-001 (Critical, fixed)** — found by the JMeter stress run: ~40+ simultaneous requests deadlocked the database connection pool
  (100 simultaneous logins: 38 × HTTP 500, the rest stalled ~30 s; JMeter stress: login 68 % errors, order placement 100 % errors).
  Root cause established with a thread dump and a pool monitor; two natural fixes were tried and *measured to be insufficient*; the real fix
  is admission control in `get_db` (`app/models.py`). After the fix the same stress run has 0 errors and 1,000 simultaneous logins degrade
  to clean `503`s instead of collapsing.
* **DEF-002 … DEF-005 (fixed in v2)** — defects of the *original* project, reproduced by running the original code from git: authentication by URL
  parameter, a crossed order book, an order book that grows without bound, and filled orders that stay `OPEN`.
* **DEF-006 (open, disclosed)** — login and sign-up have no rate limiting or lock-out.
* **The tests were checked, too** — planted bugs turn the Java suite red (6 of 20) and the Cypress scenario red; seven problems in the test code
  itself (e.g. a check that could pass on a placeholder, JMeter timers that understated the load ~8×) were found and fixed — see
  *Test-suite issues fixed* in the defect report.

## Honest limits

* One machine: the load generator and the app share a laptop (one uvicorn worker, SQLite). The load numbers show relative behaviour and failure
  modes, not production capacity.
* The six exam scenarios are numbered TC-01 … TC-06 in the order of the exam sheet; if the sheet uses other ids, change `EXAM_TESTS` in `tools/data.py` and re-run the builder.
* The Jenkins verification runs the Java Selenium suite, Cypress, JMeter and the backend suites; the (slower) Python Selenium suite is not part of the pipeline.
