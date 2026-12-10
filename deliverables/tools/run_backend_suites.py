#!/usr/bin/env python3
"""Runs the six backend suites (matching engine, consistency, throughput, API, integration, auth+employees) and records
exit code, duration, check count and last summary line in evidence/backend-suites.json (read by the traceability matrix)."""
import json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITES = [("test_matching_engine.py", "Price-time priority, partial fills, cancel, market orders", ["REQ-TRADE-01", "REQ-TRADE-03"]),
          ("test_consistency.py", "40 concurrent threads - shares/cash conserved, no overfill, cash == trade value", ["REQ-TRADE-02", "REQ-REL-01"]),
          ("test_throughput.py", "Matching-engine throughput (orders/second)", ["REQ-PERF-02"]),
          ("test_api.py", "Every REST endpoint end to end", ["REQ-TRADE-01", "REQ-TRADE-02", "REQ-AUTH-01"]),
          ("test_integration.py", "The exact call sequence the web UI makes (contract)", ["REQ-AUTH-01", "REQ-TRADE-01"]),
          ("test_auth_employees.py", "Login errors, JWT, RBAC, employee CRUD/search, sign-up validation + race", ["REQ-AUTH-01", "REQ-AUTH-02", "REQ-AUTH-04", "REQ-SEC-01", "REQ-SEC-02", "REQ-EMP-01", "REQ-EMP-02", "REQ-EMP-03", "REQ-EMP-04"])]
out = []
for name, what, reqs in SUITES:
    for f in ROOT.glob("nexustrade*.db*"): f.unlink()
    t = time.time()
    p = subprocess.run([sys.executable, name], cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, NEXUS_BCRYPT_ROUNDS="4"))
    text = p.stdout + p.stderr
    lines = [l for l in text.splitlines() if l.strip() and not re.match(r"^\d{4}-\d\d-\d\d", l) and set(l.strip()) - set("=-─")]
    out.append({"suite": name, "what": what, "requirements": reqs, "status": "PASS" if p.returncode == 0 else "FAIL",
                "duration_s": round(time.time() - t, 1), "checks": len(re.findall(r"^\[PASS\]", text, re.M)) or None,
                "summary": (lines[-1] if lines else "")[:160]})
    print(f"{name:26} {out[-1]['status']}  {out[-1]['duration_s']:>6}s  checks={out[-1]['checks']}  | {out[-1]['summary'][:80]}")
for f in ROOT.glob("nexustrade*.db*"): f.unlink()
(ROOT / "deliverables" / "evidence").mkdir(parents=True, exist_ok=True)
(ROOT / "deliverables" / "evidence" / "backend-suites.json").write_text(json.dumps({"tool": "python-backend-suites", "results": out}, indent=2))
sys.exit(0 if all(o["status"] == "PASS" for o in out) else 1)
