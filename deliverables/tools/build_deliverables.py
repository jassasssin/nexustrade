#!/usr/bin/env python3
"""Builds deliverables 6 and 7 from the REAL result files of the last runs:

    Defect_Report.xlsx / .md           (deliverable 6)
    Traceability_Matrix.xlsx / .md     (deliverable 7)

Inputs  : tests_selenium/reports/results.json            Python Selenium (pytest)
          selenium-java/target/results/*.json            Java Selenium (TestNG + Extent)
          cypress/reports/cypress-results.json           Cypress
          jmeter/results/jmeter-results.json (+ results-stress)   JMeter default load / stress
          deliverables/evidence/backend-suites.json      backend suites (tools/run_backend_suites.py)
Nothing about pass/fail is typed in by hand; the narrative content lives in tools/data.py.

usage: python3 tools/build_deliverables.py          (needs openpyxl)
"""
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

DELIV = Path(__file__).resolve().parents[1]
ROOT = DELIV.parent
NOW = datetime.now().strftime("%d %b %Y, %H:%M")


# ── load the real results ────────────────────────────────────────────────────
def load(path, label):
    p = ROOT / path
    if not p.exists():
        sys.exit(f"missing {label}: {p}  (run that suite first)")
    return json.loads(p.read_text())


_py = ROOT / "tests_selenium/reports/results.json"      # optional: not every environment (e.g. the Jenkins job) runs the Python suite
py_raw = json.loads(_py.read_text()) if _py.exists() else {"results": []}
java_raw = load("selenium-java/target/results/selenium-java-results.json", "Java Selenium results")
cy_raw = load("cypress/reports/cypress-results.json", "Cypress results")
jm_raw = load("jmeter/results/jmeter-results.json", "JMeter default-load results")
stress_p = ROOT / "jmeter/results-stress/jmeter-results.json"
jm_stress = json.loads(stress_p.read_text()) if stress_p.exists() else None
be_raw = load("deliverables/evidence/backend-suites.json", "backend suite results")

# one flat list of every executed test:  tool, id, title, case, status, seconds, reqs, evidence
tests = []
for r in py_raw["results"]:
    f = r["nodeid"].split("::")[0].split("/")[-1]
    tests.append(dict(tool="Selenium (Python/pytest)", id=r["tc_id"], title=r["tc_title"] if r["tc_id"] != "EXTRA" else r["doc"],
                      case=r["params"], status="PASS" if r["outcome"] == "passed" else "FAIL", secs=r["duration"],
                      reqs=data.PYTHON_FILE_REQS.get(f, []), evidence="tests_selenium/reports/selenium_report.html", script=f))
for r in java_raw["results"]:
    cls = {"TC-01": "TC01InvalidLoginTest", "TC-02": "TC02SignInDashboardTest", "TC-03": "TC03AddEmployeeTest", "TC-04": "TC04SearchEmployeeTest",
           "TC-05": "TC05UpdateEmployeeTest", "TC-06": "TC06LoginValidationTest"}[r["id"]]
    tests.append(dict(tool="Selenium (Java/TestNG, POM)", id=r["id"], title=r["title"], case=r["case"], status=r["status"],
                      secs=round(r["durationMs"] / 1000, 1), reqs=list(r["requirements"]),
                      evidence="selenium-java/target/extent-report/ExtentReport.html", script=cls + ".java"))
for r in cy_raw["results"]:
    tests.append(dict(tool="Cypress", id=r["id"], title=r["title"], case="", status=r["status"], secs=round(r["durationMs"] / 1000, 1),
                      reqs=data.CYPRESS_REQS.get(r["id"], []), evidence="cypress/reports/html/index.html", script="trader_journey.cy.js"))
for s in jm_raw["scenarios"]:
    t = s.get("total", {})
    tests.append(dict(tool="JMeter (default load)", id=s["id"].split("_")[0], title=s["id"].split("_", 1)[1].replace("_", " "),
                      case=f"{t.get('samples', 0)} requests, {t.get('error_pct', 0)} % errors, p95 {t.get('p95_ms', 0)} ms, {t.get('throughput_rps', 0)} req/s",
                      status=s["status"], secs=t.get("duration_s", 0), reqs=data.JMETER_REQS.get(s["id"], []),
                      evidence="jmeter/results/" + s["id"].split("_")[0] + "_" + s["id"].split("_", 1)[1] + "-dashboard/index.html", script=s["id"].split("_")[0] + ".jmx"))
if jm_stress:
    for s in jm_stress["scenarios"]:
        t = s.get("total", {})
        tests.append(dict(tool="JMeter (stress, 3-5x load)", id=s["id"].split("_")[0], title=s["id"].split("_", 1)[1].replace("_", " "),
                          case=f"{t.get('samples', 0)} requests, {t.get('error_pct', 0)} % errors, p95 {t.get('p95_ms', 0)} ms, {t.get('throughput_rps', 0)} req/s",
                          status=s["status"], secs=t.get("duration_s", 0), reqs=data.JMETER_REQS.get(s["id"], []),
                          evidence="jmeter/results-stress/" + s["id"] + "-dashboard/index.html", script=s["id"].split("_")[0] + ".jmx"))
for label, folder, tool in (("default load", "jmeter/results", "JMeter (default load)"), ("stress", "jmeter/results-stress", "JMeter (stress, 3-5x load)")):
    ip = ROOT / folder / "integrity.txt"
    if ip.exists():
        txt = ip.read_text()
        ok = "INTEGRITY: PASS" in txt
        tests.append(dict(tool=tool, id="LT-integrity", title="post-load integrity: order books uncrossed, engine healthy",
                          case=f"after the {label} run (5 symbols)", status="PASS" if ok else "FAIL", secs=0, reqs=["REQ-TRADE-03", "REQ-REL-01"],
                          evidence=folder + "/integrity.txt", script="post_load_integrity.py"))
for r in be_raw["results"]:
    tests.append(dict(tool="Backend suites (Python)", id=r["suite"].replace(".py", ""), title=r["what"],
                      case=(f"{r['checks']} checks" if r["checks"] else ""), status=r["status"], secs=r["duration_s"], reqs=r["requirements"],
                      evidence="deliverables/evidence/backend-suites.json", script=r["suite"]))


def tally(rows):
    c = Counter(x["status"] for x in rows)
    return c["PASS"], len(rows)


# ── styling helpers ──────────────────────────────────────────────────────────
HEAD = PatternFill("solid", fgColor="1F2A44")
GREEN, RED, AMBER, GREY = (PatternFill("solid", fgColor=c) for c in ("C6EFCE", "FFC7CE", "FFEB9C", "EDEDED"))
SEV = {"Critical": PatternFill("solid", fgColor="F4B6B6"), "High": PatternFill("solid", fgColor="F9D5A7"),
       "Medium": PatternFill("solid", fgColor="FFF2B3"), "Low": PatternFill("solid", fgColor="E2EFDA")}
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def sheet(wb, title, headers, rows, widths, first=False, note=None):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    r0 = 1
    if note:
        ws.cell(1, 1, note).font = Font(italic=True, color="555555")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
        ws.row_dimensions[1].height = 30
        ws.cell(1, 1).alignment = Alignment(wrap_text=True, vertical="top")
        r0 = 2
    for c, h in enumerate(headers, 1):
        cell = ws.cell(r0, c, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
    for i, row in enumerate(rows, r0 + 1):
        for c, v in enumerate(row, 1):
            cell = ws.cell(i, c, v)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = BORDER
            if isinstance(v, str):
                if v in ("PASS", "passed", "Fixed - Verified") or v.startswith("Covered - all passing"):
                    cell.fill = GREEN
                elif v in ("FAIL", "STILL FAILING") or v.startswith("NOT MET") or v.startswith("Open"):
                    cell.fill = RED
                elif v.startswith("Gap") or v.startswith("Partly"):
                    cell.fill = AMBER
                elif v in SEV:
                    cell.fill = SEV[v]
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = ws.cell(r0 + 1, 2)
    ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(headers))}{r0 + len(rows)}"
    return ws


def md_table(headers, rows):
    esc = lambda v: str(v).replace("|", "\\|").replace("\n", "<br>")
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(esc(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


# ═══ TRACEABILITY MATRIX ═════════════════════════════════════════════════════
by_req = defaultdict(list)
for t in tests:
    for rq in t["reqs"]:
        by_req[rq].append(t)

req_rows = []
for rid, title, prio, source in data.REQUIREMENTS:
    ts = by_req.get(rid, [])
    parts = []   # Python and Java Selenium are kept separate; both JMeter flavours are merged
    for name, group in (("Selenium Py", [t for t in ts if t["tool"].startswith("Selenium (Python")]),
                        ("Selenium Java", [t for t in ts if t["tool"].startswith("Selenium (Java")]),
                        ("Cypress", [t for t in ts if t["tool"] == "Cypress"]),
                        ("JMeter", [t for t in ts if t["tool"].startswith("JMeter")]),
                        ("Backend", [t for t in ts if t["tool"].startswith("Backend")])):
        if group:
            p, n = tally(group)
            parts.append(f"{name} {p}/{n}")
    defects = data.DEFECT_REQS.get(rid, [])
    open_defects = [d for d in defects if any(x["id"] == d and x["status"].startswith("Open") for x in data.DEFECTS)]
    # For "gate" tests only the default JMeter load counts as a gate; the stress run is informative
    gate = [t for t in ts if t["tool"] != "JMeter (stress, 3-5x load)"]
    stress = [t for t in ts if t["tool"] == "JMeter (stress, 3-5x load)"]
    if open_defects and not gate:
        status = "NOT MET - open defect, no passing test"
    elif not ts:
        status = "Gap - no automated test"
    elif all(t["status"] == "PASS" for t in gate):
        status = "Covered - all passing" + (" (stress run: see note)" if any(t["status"] != "PASS" for t in stress) else "")
    else:
        status = "Partly failing"
    req_rows.append([rid, title, prio, source, "\n".join(parts) or "-", len(gate), status, ", ".join(defects) or "-"])

tc_rows = []
for tid, title, reqs in data.EXAM_TESTS:
    def cell(tool_prefix):
        g = [t for t in tests if t["id"] == tid and t["tool"].startswith(tool_prefix)]
        if not g:
            return "-", "-"
        p, n = tally(g)
        return f"{p}/{n} passed", g[0]["script"]
    jr, jscript = cell("Selenium (Java")
    pr, pscript = cell("Selenium (Python")
    cy = "CYP-01 (sign-in + dashboard steps)" if tid == "TC-02" else "-"
    jm = {"TC-01": "LT-01 (invalid-credential sampler, 401 asserted)", "TC-02": "LT-01 (valid-credential sampler)"}.get(tid, "-")
    tc_rows.append([tid, title, reqs, jscript, jr, pscript, pr, cy, jm,
                    "selenium-java/target/extent-report/ExtentReport.html  +  tests_selenium/reports/selenium_report.html"])

all_rows = [[t["tool"], t["id"], t["title"], t["case"], t["script"], t["status"], t["secs"], ", ".join(t["reqs"]) or "-", t["evidence"]] for t in tests]

wb = Workbook()
sheet(wb, "Requirements", ["Req ID", "Requirement", "Priority", "Source", "Automated tests (passed/total)", "Gating tests", "Status", "Defects"],
      req_rows, [14, 62, 9, 24, 26, 9, 30, 16], first=True,
      note=f"Traceability matrix - generated {NOW} from the real result files of the last run. 'Gating tests' excludes the JMeter stress run, which is reported separately: "
           "its LT-01 login scenario had 0 errors but missed the p95 target at 100 concurrent users (capacity limit of bcrypt - see OBS-1 in the Defect Report).")
sheet(wb, "Exam test cases", ["Exam TC", "Scenario (from the exam sheet)", "Requirements", "Java script", "Java result", "Python script", "Python result",
                              "Cypress", "JMeter", "Evidence report"],
      tc_rows, [9, 38, 24, 26, 14, 30, 14, 26, 36, 52],
      note="The six scenarios of the exam test-case sheet and where each one is automated. Numbering TC-01..TC-06 follows the order of the sheet.")
sheet(wb, "All executed tests", ["Tool", "ID", "Test / scenario", "Case / data", "Script", "Result", "Seconds", "Requirements", "Evidence"],
      all_rows, [26, 12, 52, 44, 36, 9, 9, 34, 56], note=f"{len(tests)} executed items from the last run of every tool.")
dr = []
for d in data.DEFECTS:
    dr.append([d["id"], d["title"], d["severity"], d["status"], ", ".join(k for k, v in data.DEFECT_REQS.items() if d["id"] in v), d["tests"], "; ".join(d["evidence"])])
sheet(wb, "Defects", ["Defect", "Title", "Severity", "Status", "Requirements", "Found / re-tested by", "Evidence"], dr, [10, 70, 10, 22, 26, 44, 70])
wb.save(DELIV / "Traceability_Matrix.xlsx")

tot = Counter(t["status"] for t in tests if t["tool"] != "JMeter (stress, 3-5x load)")
md = [f"# Traceability Matrix - NexusTrade\n", f"_Generated {NOW} from the real result files of the last run (`python3 deliverables/tools/build_deliverables.py`)._\n",
      "## 1. Requirement -> tests -> result -> defects\n",
      md_table(["Req", "Requirement", "Priority", "Automated tests", "Status", "Defects"], [[r[0], r[1], r[2], r[4], r[6], r[7]] for r in req_rows]),
      "\n_Note: the JMeter **stress** run (3-5x the default load) is not a gate. Its LT-01 login scenario had 0 errors but missed the p95 target at 100 concurrent users "
      "(2,035 ms vs 1,500 ms) because bcrypt caps this machine at ~41 logins/s - see OBS-1 in the Defect Report. REQ-SEC-03 is NOT MET: DEF-006 is open._\n",
      "\n## 2. The six exam test cases and where they are automated\n",
      md_table(["Exam TC", "Scenario", "Requirements", "Java (TestNG + POM)", "Python (pytest + POM)", "Cypress", "JMeter"],
               [[r[0], r[1], r[2], f"`{r[3]}` - {r[4]}", f"`{r[5]}` - {r[6]}", r[7], r[8]] for r in tc_rows]),
      f"\n## 3. Totals of the last run\n\n- Gating tests executed: **{sum(tot.values())}** - PASS **{tot['PASS']}**, FAIL **{tot['FAIL']}**\n"
      + "".join(f"- {tool}: {tally([t for t in tests if t['tool'] == tool])[0]}/{len([t for t in tests if t['tool'] == tool])} passed\n"
               for tool in dict.fromkeys(t["tool"] for t in tests)),
      "\n## 4. Every executed test\n", md_table(["Tool", "ID", "Test", "Case", "Result", "Req"], [[t["tool"], t["id"], t["title"], t["case"], t["status"], ", ".join(t["reqs"]) or "-"] for t in tests]),
      "\n_Evidence per tool: Java -> `selenium-java/target/extent-report/ExtentReport.html`; Python -> `tests_selenium/reports/selenium_report.html`; "
      "Cypress -> `cypress/reports/html/index.html`; JMeter -> `jmeter/results/*-dashboard/index.html`._\n"]
(DELIV / "Traceability_Matrix.md").write_text("\n".join(md))

# ═══ DEFECT REPORT ═══════════════════════════════════════════════════════════
sev_order = ["Critical", "High", "Medium", "Low"]
by_sev = Counter(d["severity"] for d in data.DEFECTS)
by_status = Counter(d["status"] for d in data.DEFECTS)
reg_rows = [[d["id"], d["title"], d["module"], d["severity"], d["priority"], d["status"], d["found_in"], d["found_by"], d["tests"]] for d in data.DEFECTS]
det_rows = [[d["id"], d["title"], d["steps"], d["expected"], d["actual"], d["root_cause"], d["fix"], d["retest"], d["residual"], "\n".join(d["evidence"])]
            for d in data.DEFECTS]

wb = Workbook()
ws = sheet(wb, "Defect register", ["ID", "Title", "Module", "Severity", "Priority", "Status", "Found in", "Found by", "Tests that cover it"],
           reg_rows, [10, 70, 34, 10, 9, 22, 22, 46, 44], first=True,
           note=f"Defect report - generated {NOW}. Environment: {data.ENVIRONMENT}")
sheet(wb, "Defect details", ["ID", "Title", "Steps to reproduce", "Expected", "Actual", "Root cause", "Fix", "Retest result", "Residual risk", "Evidence files (deliverables/...)"],
      det_rows, [10, 40, 52, 36, 60, 64, 56, 60, 34, 52])
sheet(wb, "Summary", ["Severity", "Count"], [[s, by_sev.get(s, 0)] for s in sev_order] + [["", ""], ["Status", "Count"]] + [[k, v] for k, v in by_status.items()],
      [30, 12])
sheet(wb, "Observations", ["ID", "Observation (not a defect)"], [list(o) for o in data.OBSERVATIONS], [10, 140])
sheet(wb, "Test-suite issues fixed", ["ID", "Issue in the automation itself", "What happened and the fix"], [list(t) for t in data.TEST_SUITE_ISSUES], [8, 48, 120],
      note="Problems found in the TEST code while building it - listed because a green run is only credible if the tests themselves were checked.")
wb.save(DELIV / "Defect_Report.xlsx")

dmd = [f"# Defect Report - NexusTrade\n", f"_Generated {NOW}. Environment: {data.ENVIRONMENT}_\n",
       "## 1. Summary\n",
       f"{len(data.DEFECTS)} defects: " + ", ".join(f"**{by_sev[s]} {s}**" for s in sev_order if by_sev.get(s)) + " - "
       + ", ".join(f"{v} {k}" for k, v in by_status.items()) + ".\n",
       "Defects DEF-002 .. DEF-005 were found in the **original v1 project** (re-verified by running the original code from git); they were fixed in the v2 upgrade and "
       "re-tested on the current code. DEF-001 and DEF-006 were found on v2 by the JMeter stress run and an exploratory security probe.\n",
       md_table(["ID", "Title", "Severity", "Priority", "Status", "Found by"], [[d["id"], d["title"], d["severity"], d["priority"], d["status"], d["found_by"]] for d in data.DEFECTS]),
       "\n## 2. Severity / priority legend\n",
       "- **Critical** - data loss, security bypass or service outage; **High** - wrong results in a core flow; **Medium** - weakness that needs an attacker or unusual conditions; **Low** - cosmetic.\n"
       "- **P1** fix immediately, **P2** next release, **P3** schedule.\n"]
for d in data.DEFECTS:
    dmd += [f"\n## {d['id']} - {d['title']}\n",
            md_table(["Field", "Value"], [["Severity / Priority", f"{d['severity']} / {d['priority']}"], ["Status", d["status"]], ["Module", d["module"]],
                                          ["Found in", d["found_in"]], ["Found by", d["found_by"]], ["Covered by", d["tests"]]]),
            f"\n**Steps to reproduce**\n\n{d['steps']}\n", f"\n**Expected:** {d['expected']}\n", f"\n**Actual:** {d['actual']}\n",
            f"\n**Root cause:** {d['root_cause']}\n", f"\n**Fix:** {d['fix']}\n", f"\n**Retest:** {d['retest']}\n", f"\n**Residual risk:** {d['residual']}\n",
            "\n**Evidence:** " + "; ".join(f"`{e}`" for e in d["evidence"]) + "\n"]
dmd += ["\n## 3. Observations (not defects)\n"] + [f"- **{i}** {t}" for i, t in data.OBSERVATIONS]
dmd += ["\n\n## 4. Problems found in the test automation itself (all fixed)\n", md_table(["ID", "Issue", "What happened / fix"], [list(t) for t in data.TEST_SUITE_ISSUES])]
(DELIV / "Defect_Report.md").write_text("\n".join(dmd) + "\n")

print(f"Traceability_Matrix.xlsx / .md  - {len(req_rows)} requirements, {len(tests)} executed items")
print(f"Defect_Report.xlsx / .md        - {len(data.DEFECTS)} defects ({dict(by_status)})")
for r in req_rows:
    print(f"  {r[0]:13} {r[6]:42} {r[4].replace(chr(10), ' | ')}")
