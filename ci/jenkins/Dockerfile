# Jenkins controller for Matinee CI (ADR-015): the official LTS image plus the
# command-line tools the pipelines call. Builds run on the controller itself
# (one small VM, no agents) and use the VM's Docker through the mounted socket.
FROM jenkins/jenkins:2.580.3-lts-jdk21@sha256:161ec15b027ea80911256552191034bf2aaede1aa39dd06ca1fef60d9b585be5

USER root

# Docker CLI + buildx from Docker's signed apt repository, same version as the
# VM's Docker Engine (infra/dev-vm/install-docker.sh). The repository and the
# version string follow the Debian release of the base image.
ARG DOCKER_VERSION=29.10.1
RUN set -eu; \
    . /etc/os-release; \
    apt-get update -q; \
    apt-get install -y -q --no-install-recommends ca-certificates curl unzip; \
    install -m 0755 -d /etc/apt/keyrings; \
    curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc; \
    echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian ${VERSION_CODENAME} stable" \
      > /etc/apt/sources.list.d/docker.list; \
    apt-get update -q; \
    apt-get install -y -q --no-install-recommends \
      "docker-ce-cli=5:${DOCKER_VERSION}-1~debian.${VERSION_ID}~${VERSION_CODENAME}" \
      docker-buildx-plugin; \
    rm -rf /var/lib/apt/lists/*

# AWS CLI v2 (ECR login, describe-images), pinned version and checksum.
ARG AWSCLI_VERSION=2.43.6
ARG AWSCLI_SHA256=c435cfde7e21708fb004da4e8cf18b6bb0a2b1da8069f542df5a62627759d794
RUN set -eu; \
    curl -fsSL -o /tmp/awscli.zip "https://awscli.amazonaws.com/awscli-exe-linux-x86_64-${AWSCLI_VERSION}.zip"; \
    echo "${AWSCLI_SHA256}  /tmp/awscli.zip" | sha256sum --check --status; \
    unzip -q /tmp/awscli.zip -d /tmp; \
    /tmp/aws/install; \
    rm -rf /tmp/aws /tmp/awscli.zip

# kubectl of the same version as the cluster (k3s v1.37.3+k3s1), for the
# ECR pull-secret job only.
ARG KUBECTL_VERSION=v1.37.3
ARG KUBECTL_SHA256=9a1b55af2795b25dd288dbef62387db9b5530087ab918d28c6ad067f2e3cb07c
RUN set -eu; \
    curl -fsSL -o /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl"; \
    echo "${KUBECTL_SHA256}  /usr/local/bin/kubectl" | sha256sum --check --status; \
    chmod 0755 /usr/local/bin/kubectl

USER jenkins

# Plugins at pinned versions, installed at build time (no update centre at runtime).
COPY --chown=jenkins:jenkins plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

# Configuration as Code: everything Jenkins knows (users, credentials, jobs)
# comes from this file at every start. No setup wizard, no clicks.
COPY --chown=jenkins:jenkins casc.yaml /usr/share/jenkins/casc.yaml
ENV CASC_JENKINS_CONFIG=/usr/share/jenkins/casc.yaml \
    JAVA_OPTS="-Djenkins.install.runSetupWizard=false"
