FROM jenkins/jenkins:lts

USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-venv \
    python3-pip \
    curl \
    jq \
    && rm -rf /var/lib/apt/lists/*

# Устанавливаем Python-зависимости для автотестов, WebUI-тестов и Locust
COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/openbmc-venv \
    && /opt/openbmc-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/openbmc-venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

# Предустанавливаем необходимые плагины Jenkins
RUN jenkins-plugin-cli --plugins \
    workflow-aggregator \
    git \
    github \
    junit \
    timestamper \
    configuration-as-code \
    job-dsl

# Копируем конфигурацию Jenkins Configuration as Code (JCasC)
COPY jenkins/casc/jenkins.yaml /var/jenkins_home/casc_configs/jenkins.yaml
RUN chown -R jenkins:jenkins /var/jenkins_home/casc_configs /opt/openbmc-venv

USER jenkins

ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false"
ENV CASC_JENKINS_CONFIG="/var/jenkins_home/casc_configs/jenkins.yaml"
