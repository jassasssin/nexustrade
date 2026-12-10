# Jenkins pipeline

Deliverable **8**. The pipeline is the [`Jenkinsfile`](../Jenkinsfile) in the repository root (declarative syntax).

| Stage | What it does | Fails the build when |
|---|---|---|
| Checkout / Tool versions | `checkout scm`, prints JDK / Maven / JMeter / Node / Python / Chromium versions | — |
| Setup | Python venv + `requirements.txt`, `npm install && npm run build` for the UI | install/build error |
| Backend test suites | the six Python suites (engine, consistency, throughput, API, integration, auth/employees — 69 checks) | any suite fails |
| **Selenium (Java)** | `mvn test` in `selenium-java/` — the 6 exam scenarios, TestNG + POM; publishes the **Extent report**, JUnit results | any test fails |
| **Cypress** | `npm test` in `cypress/` (Electron browser) — scenario CYP-01; publishes the mochawesome report | the test fails |
| **JMeter** | `jmeter/scripts/run.sh` — LT-01/02/03, HTML dashboards, **SLA gate** (errors ≤ 1 %, p95 targets) + order-book integrity check | an SLA or the integrity check fails |
| JMeter stress *(optional)* | tick `RUN_STRESS` under *Build with Parameters*; informational, marks the stage UNSTABLE instead of failing | never fails |
| Defect report + traceability matrix | regenerates both workbooks from the result files of this build | script error |
| *post* | publishes 5 HTML reports (Extent, Cypress, JMeter ×3) and archives screenshots, logs, videos, JTL results, defect report, matrix | — |

The Python Selenium suite (`tests_selenium/`, 43 tests, ~6 min) is deliberately not part of the pipeline: the Java suite covers the same six exam scenarios.

## Try it — one command (needs Docker)

```bash
./jenkins/run_in_docker.sh
```

It builds a Jenkins image containing every tool (`Dockerfile`: Jenkins LTS + Maven, JMeter, Node, Python, Chromium + chromedriver, Xvfb), copies the working tree
into a throw-away git repository (your real repository is not touched), starts Jenkins on <http://localhost:8085>, creates the job from `job-config.xml`,
runs it, and saves the console log, the stage timings and the archived artifacts to `jenkins/last-run/`. Jenkins then stays up so the reports can be opened:
**Extent report**, **Cypress report** and the **JMeter LT-0x** links on the job page, plus *Stage View*. Stop it with `docker rm -f nexustrade-jenkins`.

The first run also builds the image and downloads npm / Maven / Cypress dependencies, so it takes noticeably longer; the pipeline itself took **about 4 minutes** (238 s) in the verified run. `STOP_AFTER=1` removes the container when it is done; `JENKINS_PORT=9090` changes the port.

## Using it in a real Jenkins

Create a *Pipeline* job → *Pipeline script from SCM* → your repository → script path `Jenkinsfile`. The agent needs JDK 17+, Maven, JMeter 5.6 on the PATH, Node 20+,
Python 3 with `venv`, Chromium + chromedriver (or Chrome — then drop `CHROME_BINARY` / `CHROMEDRIVER_PATH` from the `environment` block and Selenium Manager downloads the driver),
and Xvfb/GTK libraries for Electron. Plugins: *Pipeline*, *Git*, *JUnit*, *HTML Publisher*, *Timestamper* (`plugins.txt`). Add a trigger (`pollSCM` or a webhook) to run it on every push.

## Notes

* The container is Linux **arm64** on Apple silicon; Google publishes no Chrome-for-Testing builds for Linux arm64, so the image uses Debian's `chromium` + `chromium-driver`
  and the Selenium suite reads `CHROME_BINARY` / `CHROMEDRIVER_PATH`. The tests are unchanged; the browser is Chromium 156 there versus Chrome 158 on the Mac.
* The image disables Jenkins' login and the report content-security-policy (so the HTML reports can run their JavaScript). That is fine for a local demo and **not** for a shared server.
* `-Dhudson.plugins.git.GitSCM.ALLOW_LOCAL_CHECKOUT=true` is only needed because the demo job checks out a local `file://` repository.
