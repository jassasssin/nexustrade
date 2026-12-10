# Jenkins with every tool the NexusTrade pipeline needs (JDK from the base image, Maven, JMeter, Node, Python, Chromium).
# Works on arm64 (Apple silicon) and amd64.   Build + run + execute the pipeline:  ./jenkins/run_in_docker.sh
FROM jenkins/jenkins:lts
USER root

ARG MAVEN_VERSION=3.9.16
ARG JMETER_VERSION=5.6.3
ARG NODE_VERSION=22.12.0

# Python (venv for the app), Chromium + its driver (Selenium), libraries + Xvfb (Cypress/Electron)
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-venv python3-pip curl ca-certificates xz-utils unzip git procps \
        chromium chromium-driver fonts-liberation \
        xvfb xauth libgtk-3-0t64 libgbm1 libnss3 libxss1 libasound2t64 libxtst6 libnotify4 \
    && rm -rf /var/lib/apt/lists/*

# Maven, JMeter (checksums verified) and Node (official tarball, matching CPU architecture)
RUN set -eux; \
    curl -fsSL -o /tmp/maven.tgz  https://dlcdn.apache.org/maven/maven-3/${MAVEN_VERSION}/binaries/apache-maven-${MAVEN_VERSION}-bin.tar.gz; \
    echo "$(curl -fsSL https://dlcdn.apache.org/maven/maven-3/${MAVEN_VERSION}/binaries/apache-maven-${MAVEN_VERSION}-bin.tar.gz.sha512 | cut -d' ' -f1)  /tmp/maven.tgz" | sha512sum -c -; \
    mkdir -p /opt/maven && tar -xzf /tmp/maven.tgz -C /opt/maven --strip-components=1; \
    curl -fsSL -o /tmp/jmeter.tgz https://dlcdn.apache.org/jmeter/binaries/apache-jmeter-${JMETER_VERSION}.tgz; \
    echo "$(curl -fsSL https://dlcdn.apache.org/jmeter/binaries/apache-jmeter-${JMETER_VERSION}.tgz.sha512 | cut -d' ' -f1)  /tmp/jmeter.tgz" | sha512sum -c -; \
    mkdir -p /opt/jmeter && tar -xzf /tmp/jmeter.tgz -C /opt/jmeter --strip-components=1; \
    case "$(dpkg --print-architecture)" in arm64) NA=arm64;; amd64) NA=x64;; *) echo unsupported arch; exit 1;; esac; \
    curl -fsSL https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${NA}.tar.xz | tar -xJ -C /opt; \
    ln -s /opt/node-v${NODE_VERSION}-linux-${NA} /opt/node; \
    rm -f /tmp/maven.tgz /tmp/jmeter.tgz
ENV PATH="/opt/node/bin:/opt/maven/bin:/opt/jmeter/bin:${PATH}"

# the pipeline checks out a local git repository mounted from the host (different owner)
RUN git config --system --add safe.directory '*'

USER jenkins
COPY --chown=jenkins:jenkins plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

# local demo instance: no set-up wizard / no login; empty CSP so the published Extent / JMeter / Cypress reports can run their JavaScript;
# the git plugin refuses file:// repositories unless told otherwise (the job builds a snapshot mounted at /repo)
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false -Dhudson.model.DirectoryBrowserSupport.CSP= -Dhudson.plugins.git.GitSCM.ALLOW_LOCAL_CHECKOUT=true"
