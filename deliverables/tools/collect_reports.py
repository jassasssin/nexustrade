#!/usr/bin/env python3
"""Copies the reports of the last runs from the tools' build folders (git-ignored) to deliverables/reports/ at stable paths."""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "deliverables" / "reports"
shutil.rmtree(OUT, ignore_errors=True)


def copy(src, dst, skip_jtl=False):
    s, d = ROOT / src, OUT / dst
    if not s.exists():
        print(f"  (missing) {src}")
        return
    ignore = shutil.ignore_patterns("*.jtl", "*-jmeter.log") if skip_jtl else None
    if s.is_dir():
        shutil.copytree(s, d, ignore=ignore)
    else:
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, d)
    print(f"  {src}  ->  deliverables/reports/{dst}")


copy("selenium-java/target/extent-report", "1-selenium-java/extent-report")          # Extent HTML + screenshots
copy("selenium-java/target/logs", "1-selenium-java/logs")                            # Log4j2 log
copy("selenium-java/target/results/selenium-java-results.json", "1-selenium-java/results.json")
copy("tests_selenium/reports", "1b-selenium-python")                                 # pytest + Selenium (earlier suite, same 6 scenarios + extras)
copy("cypress/reports/html", "2-cypress/report")
copy("cypress/screenshots", "2-cypress/screenshots")
copy("cypress/videos", "2-cypress/videos")
copy("cypress/logs", "2-cypress/logs")
copy("jmeter/results", "3-jmeter/default-load")
copy("jmeter/results-stress", "3-jmeter/stress-AFTER-fix", skip_jtl=True)
copy("jmeter/results-stress-BEFORE-fix", "3-jmeter/stress-BEFORE-fix", skip_jtl=True)
total = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1048576
print(f"done - {total:.1f} MB in deliverables/reports/")
