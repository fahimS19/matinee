#!/usr/bin/env bash
# Installs Docker Engine + the Compose plugin on the DEV VM, for Jenkins (ADR-015).
# DEV only: k3s has its own containerd and does not use Docker; Jenkins runs in
# Docker Compose outside the cluster and builds the images with this Docker.
# Safe to run again (apt skips packages that are already at the pinned version).
#
# Run as root (Vagrant provisioner "docker").
set -euo pipefail

# Pinned package versions from Docker's apt repository for Ubuntu 24.04 (noble).
DOCKER_VERSION="5:29.10.1-1~ubuntu.24.04~noble"
CONTAINERD_VERSION="2.4.2-4~ubuntu.24.04~noble"
BUILDX_VERSION="0.39.1-1~ubuntu.24.04~noble"
COMPOSE_VERSION="5.8.1-1~ubuntu.24.04~noble"

log() { echo "[install-docker] $*"; }

# Docker's signing key and repository (the official install steps for Ubuntu).
if [[ ! -f /etc/apt/sources.list.d/docker.list ]]; then
  log "adding Docker's apt repository"
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL --retry 3 https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
fi

log "installing Docker ${DOCKER_VERSION}"
DEBIAN_FRONTEND=noninteractive apt-get install -y -q \
  "docker-ce=${DOCKER_VERSION}" \
  "docker-ce-cli=${DOCKER_VERSION}" \
  "containerd.io=${CONTAINERD_VERSION}" \
  "docker-buildx-plugin=${BUILDX_VERSION}" \
  "docker-compose-plugin=${COMPOSE_VERSION}"

# Keep "apt upgrade" from moving Docker off the pinned versions.
apt-mark hold docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin > /dev/null

systemctl enable --now docker > /dev/null
log "done: $(docker --version)"
