"""Self-contained HTML report: exam test-case -> automated result traceability, with evidence."""
from __future__ import annotations

import html
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List

e = html.escape

CSS = """
:root{--bg:#070a12;--card:#0e1420;--line:#1d2638;--txt:#e6ecf8;--mut:#8b97ad;--ok:#2de2c0;--bad:#ff5c7c;--warn:#ffb547;--acc:#6ea8fe}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(1200px 600px at 80% -10%,#10223f55,transparent),var(--bg);color:var(--txt);
font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;padding:40px 24px 80px}
.wrap{max-width:1120px;margin:0 auto}h1{font-size:30px;margin:0 0 4px;letter-spacing:-.02em}h1 b{color:var(--ok)}
h2{font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:var(--mut);margin:38px 0 12px;font-weight:600}
.sub{color:var(--mut);margin:0 0 22px}.meta{display:flex;flex-wrap:wrap;gap:8px 22px;color:var(--mut);font-size:13px;margin-bottom:26px}
.meta b{color:var(--txt);font-weight:600}.cards{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card small{color:var(--mut);font-size:11px;letter-spacing:.12em;text-transform:uppercase}.card .v{font-size:30px;font-weight:700;margin-top:4px}
.v.ok{color:var(--ok)}.v.bad{color:var(--bad)}.bar{height:8px;border-radius:99px;background:#1a2336;overflow:hidden;margin:16px 0 0}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--ok),#4cc9f0)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
th,td{padding:12px 14px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:11px;letter-spacing:.12em;
text-transform:uppercase;color:var(--mut);background:#0b111c}tr:last-child td{border-bottom:0}td.id{font-family:ui-monospace,Menlo,monospace;color:var(--acc);white-space:nowrap}
.pill{display:inline-block;padding:2px 11px;border-radius:99px;font-size:12px;font-weight:700;letter-spacing:.04em}
.pass{background:#12342e;color:var(--ok);border:1px solid #1d5a4d}.fail{background:#3a1520;color:var(--bad);border:1px solid #6b2433}
.skip{background:#3a2e12;color:var(--warn);border:1px solid #6b5420}.mut{color:var(--mut)}
details{background:var(--card);border:1px solid var(--line);border-radius:14px;margin:10px 0;overflow:hidden}
summary{cursor:pointer;padding:13px 16px;display:flex;gap:12px;align-items:center;list-style:none}summary::-webkit-details-marker{display:none}
summary .nm{flex:1;font-weight:600}summary .tm{color:var(--mut);font-size:13px}.body{padding:4px 18px 18px;border-top:1px solid var(--line)}
.body h4{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:16px 0 6px}
ol.steps{margin:0;padding-left:22px}ol.steps li{margin:3px 0}ol.steps li::marker{color:var(--ok)}
pre{background:#0a0f19;border:1px solid var(--line);border-radius:10px;padding:12px;overflow:auto;font-size:12.5px;color:#ffb3c0;white-space:pre-wrap}
img.shot{width:100%;border:1px solid var(--line);border-radius:10px;margin-top:6px}.exp{color:#c3cde0}
footer{margin-top:44px;color:var(--mut);font-size:12.5px;text-align:center}
@media(max-width:800px){.cards{grid-template-columns:repeat(2,1fr)}}
"""


def _pill(outcome: str) -> str:
    cls, label = {"passed": ("pass", "PASS"), "failed": ("fail", "FAIL"), "skipped": ("skip", "SKIP")}[outcome]
    return f'<span class="pill {cls}">{label}</span>'


def _group_outcome(items: List[Dict[str, Any]]) -> str:
    if any(i["outcome"] == "failed" for i in items):
        return "failed"
    if all(i["outcome"] == "skipped" for i in items):
        return "skipped"
    return "passed"


def build_report(results: List[Dict[str, Any]], meta: Dict[str, str], out_dir: Path) -> Path:
    results = sorted(results, key=lambda r: (r["tc_id"] == "EXTRA", r["tc_id"], r["nodeid"]))
    total = len(results)
    passed = sum(r["outcome"] == "passed" for r in results)
    failed = sum(r["outcome"] == "failed" for r in results)
    dur = sum(r["duration"] for r in results)
    rate = (passed / total * 100) if total else 0

    core: "OrderedDict[str, List[Dict[str, Any]]]" = OrderedDict()
    for r in results:
        if r["tc_id"] != "EXTRA":
            core.setdefault(r["tc_id"], []).append(r)

    rows = []
    for tc_id, items in core.items():
        out = _group_outcome(items)
        rows.append(f"<tr><td class='id'>{e(tc_id)}</td><td><b>{e(items[0]['tc_title'])}</b>"
                    f"<div class='mut' style='font-size:13px;margin-top:2px'>{e(items[0]['expected'])}</div></td>"
                    f"<td>Selenium</td><td>{len(items)}</td><td>{_pill(out)}</td>"
                    f"<td class='mut'>{sum(i['duration'] for i in items):.1f}s</td></tr>")

    extras = [r for r in results if r["tc_id"] == "EXTRA"]
    extra_rows = "".join(
        f"<tr><td class='id'>EXTRA</td><td>{e(r['doc'].splitlines()[0] if r['doc'] else r['name'])}</td>"
        f"<td>{_pill(r['outcome'])}</td><td class='mut'>{r['duration']:.1f}s</td></tr>" for r in extras)

    def detail(r: Dict[str, Any]) -> str:
        label = f"{r['tc_id']} · {r['tc_title']}" if r["tc_id"] != "EXTRA" else (r["doc"].splitlines()[0] if r["doc"] else r["name"])
        sub = f" <span class='mut'>[{e(r['params'])}]</span>" if r["params"] else ""
        steps = "".join(f"<li>{e(s)}</li>" for s in r["steps"]) or "<li class='mut'>(no steps recorded)</li>"
        parts = [f"<h4>Steps executed</h4><ol class='steps'>{steps}</ol>"]
        if r["expected"]:
            parts.insert(0, f"<h4>Expected result</h4><div class='exp'>{e(r['expected'])}</div>")
        if r["notes"]:
            parts.append("<h4>Observed values</h4><ul>" + "".join(f"<li>{e(n)}</li>" for n in r["notes"]) + "</ul>")
        if r["error"]:
            parts.append(f"<h4>Failure</h4><pre>{e(r['error'])}</pre>")
        if r["console_errors"]:
            parts.append("<h4>Browser console errors</h4><pre>" + e("\n".join(r["console_errors"])) + "</pre>")
        if r["screenshot"]:
            parts.append(f"<h4>Screenshot at end of test</h4><img class='shot' alt='screenshot' src='data:image/jpeg;base64,{r['screenshot']}'>")
        return (f"<details{' open' if r['outcome'] == 'failed' else ''}><summary>{_pill(r['outcome'])}"
                f"<span class='nm'>{e(label)}{sub}</span><span class='tm'>{r['duration']:.1f}s</span></summary>"
                f"<div class='body'>{''.join(parts)}</div></details>")

    meta_html = "".join(f"<span>{e(k.capitalize())}: <b>{e(v)}</b></span>" for k, v in meta.items())
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>NexusTrade - Selenium Test Report</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style></head><body><div class="wrap">
<h1>NEXUS<b>TRADE</b> · Selenium test report</h1>
<p class="sub">Automated UI tests of the NexusTrade web application, traced back to the exam test-case sheet.</p>
<div class="meta">{meta_html}</div>
<div class="cards">
<div class="card"><small>Tests run</small><div class="v">{total}</div></div>
<div class="card"><small>Passed</small><div class="v ok">{passed}</div></div>
<div class="card"><small>Failed</small><div class="v {'bad' if failed else ''}">{failed}</div></div>
<div class="card"><small>Pass rate</small><div class="v">{rate:.0f}%</div></div>
<div class="card"><small>Duration</small><div class="v">{dur:.0f}s</div></div></div>
<div class="bar"><i style="width:{rate:.1f}%"></i></div>
<h2>Test-case traceability</h2>
<table><tr><th>ID</th><th>Test case &amp; expected result</th><th>Automation</th><th>Sub-cases</th><th>Result</th><th>Time</th></tr>{''.join(rows)}</table>
{f"<h2>Additional coverage</h2><table><tr><th>Type</th><th>Scenario</th><th>Result</th><th>Time</th></tr>{extra_rows}</table>" if extras else ''}
<h2>Execution details &amp; evidence</h2>
{''.join(detail(r) for r in results)}
<footer>Generated by pytest + Selenium WebDriver · evidence screenshots are embedded in this file</footer>
</div></body></html>"""
    path = out_dir / "selenium_report.html"
    path.write_text(doc, encoding="utf-8")
    return path
