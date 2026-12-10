#!/usr/bin/env python3
"""Reads the JMeter .jtl files of a run, computes the statistics and checks them against sla.json.
Writes results/jmeter-results.json and results/SUMMARY.md; exit code 1 if any scenario misses its SLA.

    python3 scripts/check_sla.py [results_dir]
"""
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
RESULTS = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results"
SLA = json.loads((HERE / "sla.json").read_text())


def pct(sorted_values, p):
    if not sorted_values:
        return 0
    return sorted_values[max(0, math.ceil(p / 100 * len(sorted_values)) - 1)]


def stats(rows):
    el = sorted(int(r["elapsed"]) for r in rows)
    start = min(int(r["timeStamp"]) for r in rows)
    end = max(int(r["timeStamp"]) + int(r["elapsed"]) for r in rows)
    errors = sum(1 for r in rows if r["success"].lower() != "true")
    secs = max((end - start) / 1000, 0.001)
    return {"samples": len(rows), "errors": errors, "error_pct": round(100 * errors / len(rows), 2),
            "avg_ms": round(sum(el) / len(el), 1), "min_ms": el[0], "p50_ms": pct(el, 50), "p90_ms": pct(el, 90),
            "p95_ms": pct(el, 95), "p99_ms": pct(el, 99), "max_ms": el[-1],
            "throughput_rps": round(len(rows) / secs, 1), "duration_s": round(secs, 1)}


def main():
    report, ok = [], True
    for jtl in sorted(RESULTS.glob("LT-*.jtl")):
        name = jtl.stem
        with jtl.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            report.append({"id": name, "status": "FAIL", "reason": "no samples recorded"})
            ok = False
            continue
        total = stats(rows)
        per_label = {}
        for label in sorted({r["label"] for r in rows}):
            per_label[label] = stats([r for r in rows if r["label"] == label])
        target = SLA.get(name, {})
        problems = []
        if "max_error_pct" in target and total["error_pct"] > target["max_error_pct"]:
            problems.append(f"error rate {total['error_pct']}% > {target['max_error_pct']}%")
        if "p95_ms" in target and total["p95_ms"] > target["p95_ms"]:
            problems.append(f"p95 {total['p95_ms']} ms > {target['p95_ms']} ms")
        status = "PASS" if not problems else "FAIL"
        ok &= status == "PASS"
        failures = {}
        for r in rows:
            if r["success"].lower() != "true":
                key = f"{r['label']} -> HTTP {r['responseCode']}: {r['failureMessage'][:140] or r['responseMessage'][:80]}"
                failures[key] = failures.get(key, 0) + 1
        report.append({"id": name, "status": status, "sla": target, "problems": problems, "total": total,
                       "labels": per_label, "failure_breakdown": failures})

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "jmeter-results.json").write_text(json.dumps({"tool": "jmeter", "scenarios": report}, indent=2))

    md = ["# JMeter load-test summary", "", "| Scenario | Samples | Errors | Avg ms | p95 ms | p99 ms | Max ms | Req/s | SLA (err% / p95) | Result |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    for r in report:
        if "total" not in r:
            md.append(f"| {r['id']} | - | - | - | - | - | - | - | - | **FAIL** ({r['reason']}) |")
            continue
        t, s = r["total"], r["sla"]
        md.append(f"| {r['id']} | {t['samples']} | {t['errors']} ({t['error_pct']}%) | {t['avg_ms']} | {t['p95_ms']} | {t['p99_ms']} | {t['max_ms']} | "
                  f"{t['throughput_rps']} | ≤{s.get('max_error_pct')}% / ≤{s.get('p95_ms')} ms | **{r['status']}** |")
    for r in report:
        if r.get("failure_breakdown"):
            md += ["", f"### Failures in {r['id']}", ""] + [f"- {n}× {k}" for k, n in r["failure_breakdown"].items()]
        if r.get("problems"):
            md += ["", f"**{r['id']} missed its SLA:** " + "; ".join(r["problems"])]
    (RESULTS / "SUMMARY.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
