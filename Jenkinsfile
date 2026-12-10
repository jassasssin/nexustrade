// NexusTrade - CI pipeline (declarative).
// Runs: backend suites -> Selenium (Java, Page Object Model, TestNG, Extent report) -> Cypress -> JMeter load test
//       -> Defect Report + Traceability Matrix, and publishes every report.
// Requires on the agent: JDK 17+, Maven, JMeter 5.6, Node 20+, Python 3, Chromium + chromedriver, Xvfb (for Cypress).
// jenkins/Dockerfile builds a Jenkins image that has all of it:  see jenkins/README.md
// Plugins used: git, workflow-aggregator, junit, htmlpublisher, timestamper.
pipeline {
    agent any

    options {
        timestamps()
        timeout(time: 60, unit: 'MINUTES')
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10', artifactNumToKeepStr: '5'))
    }

    parameters {
        booleanParam(name: 'RUN_STRESS', defaultValue: false,
                     description: 'Also run the JMeter STRESS configuration (3-5x load). Informational: never fails the build.')
    }

    environment {
        CI                   = 'true'                                // headless Chrome flags for containers (see DriverFactory)
        APP_PYTHON           = "${WORKSPACE}/.venv/bin/python"       // interpreter that starts the app under test
        CHROME_BINARY        = '/usr/bin/chromium'                   // Selenium (Java): browser + driver installed in the image
        CHROMEDRIVER_PATH    = '/usr/bin/chromedriver'               // (Chrome for Testing has no Linux arm64 build to download)
        CYPRESS_BROWSER      = 'electron'                            // Cypress: its bundled browser
        CYPRESS_CACHE_FOLDER = "${JENKINS_HOME}/.cache/Cypress"      // survives workspace clean-ups
        ELECTRON_EXTRA_LAUNCH_ARGS = '--no-sandbox --disable-gpu --disable-dev-shm-usage'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                sh 'git log -1 --pretty="commit %h  %s" || true'
            }
        }

        stage('Tool versions') {
            steps {
                sh '''
                    java -version 2>&1 | head -1
                    mvn -v | head -1
                    jmeter -v 2>&1 | grep -i "apache jmeter" | head -1 || true
                    node -v; npm -v; python3 --version
                    ${CHROME_BINARY} --version || true
                '''
            }
        }

        stage('Setup') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet --upgrade pip
                    .venv/bin/pip install --quiet -r requirements.txt openpyxl
                    cd frontend && npm install --no-audit --no-fund && npm run build
                '''
            }
        }

        stage('Backend test suites') {
            steps { sh '.venv/bin/python deliverables/tools/run_backend_suites.py' }
        }

        stage('Selenium (Java) - POM, TestNG, Extent, Log4j2') {
            steps { sh 'cd selenium-java && mvn -B test' }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'selenium-java/target/surefire-reports/TEST-*.xml'
                }
            }
        }

        stage('Cypress - trader journey') {
            steps {
                sh '''
                    cd cypress
                    npm install --no-audit --no-fund
                    npx cypress install
                    npm test
                '''
            }
        }

        stage('JMeter - 3 load scenarios (SLA gate)') {
            // exits non-zero if an SLA (errors <= 1 %, p95 target) or the post-load integrity check fails
            steps { sh 'cd jmeter && ./scripts/run.sh' }
        }

        stage('JMeter - stress (informational)') {
            when { expression { params.RUN_STRESS } }
            steps {
                catchError(buildResult: 'SUCCESS', stageResult: 'UNSTABLE') {
                    sh '''
                        cd jmeter
                        LT01_ARGS="-Jusers=100 -Jramp=10 -Jloops=5" LT02_ARGS="-Jusers=100 -Jramp=10 -Jloops=10" \
                        LT03_ARGS="-Jusers=300 -Jramp=10 -Jloops=20" RESULTS_DIR="$PWD/results-stress" ./scripts/run.sh
                    '''
                }
            }
        }

        stage('Defect report + traceability matrix') {
            steps { sh '.venv/bin/python deliverables/tools/build_deliverables.py' }
        }
    }

    post {
        always {
            publishHTML(target: [allowMissing: true, alwaysLinkToLastBuild: true, keepAll: true,
                                 reportDir: 'selenium-java/target/extent-report', reportFiles: 'ExtentReport.html',
                                 reportName: 'Extent report (Selenium Java)'])
            publishHTML(target: [allowMissing: true, alwaysLinkToLastBuild: true, keepAll: true,
                                 reportDir: 'cypress/reports/html', reportFiles: 'index.html',
                                 reportName: 'Cypress report'])
            publishHTML(target: [allowMissing: true, alwaysLinkToLastBuild: true, keepAll: true,
                                 reportDir: 'jmeter/results/LT-01_login_load-dashboard', reportFiles: 'index.html',
                                 reportName: 'JMeter LT-01 login'])
            publishHTML(target: [allowMissing: true, alwaysLinkToLastBuild: true, keepAll: true,
                                 reportDir: 'jmeter/results/LT-02_order_placement_load-dashboard', reportFiles: 'index.html',
                                 reportName: 'JMeter LT-02 orders'])
            publishHTML(target: [allowMissing: true, alwaysLinkToLastBuild: true, keepAll: true,
                                 reportDir: 'jmeter/results/LT-03_market_data_read_load-dashboard', reportFiles: 'index.html',
                                 reportName: 'JMeter LT-03 market data'])
            archiveArtifacts allowEmptyArchive: true, artifacts: [
                'selenium-java/target/extent-report/**', 'selenium-java/target/logs/**', 'selenium-java/target/results/**',
                'cypress/reports/**', 'cypress/screenshots/**', 'cypress/videos/**', 'cypress/logs/**',
                'jmeter/results/**', 'jmeter/results-stress/**',
                'deliverables/Defect_Report.*', 'deliverables/Traceability_Matrix.*', 'deliverables/evidence/backend-suites.json'
            ].join(',')
        }
        success { echo 'All gates passed: backend suites, Selenium (Java), Cypress, JMeter SLA + integrity.' }
        failure { echo 'A gate failed - open the stage log and the published reports for the evidence.' }
    }
}
