#!/usr/bin/env bash
# Installs Argo CD and hands the cluster over to Git (ADR-016, #661154/#661155).
# The same script for DEV (Vagrant provisioner "argocd") and PROD (first boot).
# Safe to run again: everything is written with "apply" or only when changed.
#
# What it does:
#   1. DEV only: loads the Sealed Secrets key made on the laptop (ADR-052), so
#      the sealed secrets in Git can be decrypted, also after "vagrant destroy".
#   2. Stores the read-only deploy key with which Argo CD reads the repository (ADR-051).
#   3. Installs the pinned Argo CD chart through k3s's built-in Helm controller.
#   4. Creates the root Application "root": from then on Argo CD installs
#      everything listed in deploy/argocd/<env>/ and keeps it equal to Git.
#
# Environment variables:
#   MATINEE_ENV       dev | prod (required)
#   REPO_KEY_FILE     private SSH deploy key of the repository (required)
#   SEALING_KEY_DIR   DEV: folder with tls.crt + tls.key of the Sealed Secrets key
#   TARGET_REVISION   branch Argo CD follows (optional, default main)
#
# Run as root, for example:
#   sudo MATINEE_ENV=dev REPO_KEY_FILE=/tmp/key SEALING_KEY_DIR=/tmp/sealing ./install-argocd.sh
set -euo pipefail

ARGOCD_CHART_VERSION="10.20.6" # Argo CD v3.6.4
REPO_URL="git@github.com:fahimS19/matinee.git"
MANIFESTS=/var/lib/rancher/k3s/server/manifests
TARGET_REVISION="${TARGET_REVISION:-main}"

log() { echo "[install-argocd] $*"; }
fail() { echo "[install-argocd] ERROR: $*" >&2; exit 1; }
kubectl() { k3s kubectl "$@"; }

case "${MATINEE_ENV:-}" in
  dev) DOMAIN=argocd.matinee.local ;;
  prod) DOMAIN=localhost ;; # PROD Argo CD is reached only through an SSM port forward
  *) fail "MATINEE_ENV must be dev or prod" ;;
esac
[[ -s "${REPO_KEY_FILE:-}" ]] || fail "REPO_KEY_FILE is missing or empty"

# --- 1. namespace -------------------------------------------------------------
# Labelled so that DEV's admin HTTPRoute (argocd.matinee.local) may attach to
# matinee-gateway (ADR-034). PROD has no such route.
kubectl apply -f - > /dev/null <<EOF
apiVersion: v1
kind: Namespace
metadata:
  name: argocd
  labels:
    app.kubernetes.io/part-of: matinee
    matinee.io/gateway-access: "$([[ $MATINEE_ENV == dev ]] && echo true || echo false)"
EOF

# --- 2. DEV: Sealed Secrets key -----------------------------------------------
# The controller (installed later by Argo CD) uses an existing Secret with
# this label instead of making its own key.
if [[ "$MATINEE_ENV" == dev ]]; then
  [[ -s "${SEALING_KEY_DIR:-}/tls.crt" && -s "$SEALING_KEY_DIR/tls.key" ]] \
    || fail "SEALING_KEY_DIR must hold tls.crt and tls.key"
  kubectl -n kube-system create secret tls sealed-secrets-key \
      --cert="$SEALING_KEY_DIR/tls.crt" --key="$SEALING_KEY_DIR/tls.key" \
      --dry-run=client -o yaml \
    | kubectl label --local -f - -o yaml sealedsecrets.bitnami.com/sealed-secrets-key=active \
    | kubectl apply -f - > /dev/null
  log "Sealed Secrets key loaded into kube-system"
fi

# --- 3. repository credential -------------------------------------------------
# A Secret with this label is how Argo CD learns a repository and its key.
kubectl -n argocd create secret generic repo-matinee \
    --from-literal=type=git \
    --from-literal=url="$REPO_URL" \
    --from-file=sshPrivateKey="$REPO_KEY_FILE" \
    --dry-run=client -o yaml \
  | kubectl label --local -f - -o yaml argocd.argoproj.io/secret-type=repository \
  | kubectl apply -f - > /dev/null
log "repository credential stored"

# --- 4. Argo CD, trimmed (ARCHITECTURE.md §3.1, §9) ----------------------------
# k3s installs every HelmChart file in its manifests folder (helm-controller),
# so no helm binary is needed. No Dex (local admin only), no notifications
# controller, no ApplicationSet controller; small memory limits.
cat > "$MANIFESTS/argocd.yaml.tmp" <<EOF
apiVersion: helm.cattle.io/v1
kind: HelmChart
metadata:
  name: argo-cd
  namespace: kube-system
spec:
  repo: https://argoproj.github.io/argo-helm
  chart: argo-cd
  version: ${ARGOCD_CHART_VERSION}
  targetNamespace: argocd
  valuesContent: |-
    # Plain names: argocd-server, argocd-repo-server, ... (as in Argo CD's docs)
    fullnameOverride: argocd
    global:
      domain: ${DOMAIN}
    configs:
      params:
        # TLS ends before Argo CD: at Traefik (DEV, plain HTTP on the
        # host-only network) or in the SSM tunnel (PROD).
        server.insecure: true
        # Compare Git and cluster with a server dry run, so fields the API
        # server fills in (e.g. in StatefulSet volume claims) are no diff.
        controller.diff.server.side: true
        # Fewer syncs and applies at the same time: each apply holds the API
        # schemas in memory, and 16 apps at once pushed the controller past
        # its limit (OOMKilled on the first DEV sync, 10 Dec).
        controller.status.processors: 5
        controller.operation.processors: 3
        controller.kubectl.parallelism.limit: 2
      cm:
        exec.enabled: false
        # Lets the root app wait for each child Application to be Healthy
        # before the next sync wave (the documented Argo CD snippet).
        resource.customizations.health.argoproj.io_Application: |
          hs = {}
          hs.status = "Progressing"
          hs.message = ""
          if obj.status ~= nil then
            if obj.status.health ~= nil then
              hs.status = obj.status.health.status
              if obj.status.health.message ~= nil then
                hs.message = obj.status.health.message
              end
            end
          end
          return hs
    dex:
      enabled: false
    notifications:
      enabled: false
    applicationSet:
      replicas: 0
    controller:
      # GOMEMLIMIT makes Go collect garbage harder before the container limit.
      env:
        - name: GOMEMLIMIT
          value: 600MiB
      resources:
        requests: { cpu: 100m, memory: 256Mi }
        limits: { cpu: 1000m, memory: 768Mi }
    repoServer:
      resources:
        requests: { cpu: 50m, memory: 64Mi }
        limits: { cpu: 1000m, memory: 256Mi }
    server:
      resources:
        requests: { cpu: 25m, memory: 48Mi }
        limits: { cpu: 500m, memory: 128Mi }
    redis:
      resources:
        requests: { cpu: 10m, memory: 16Mi }
        limits: { cpu: 200m, memory: 64Mi }
EOF
if cmp -s "$MANIFESTS/argocd.yaml.tmp" "$MANIFESTS/argocd.yaml"; then
  rm "$MANIFESTS/argocd.yaml.tmp"
  log "Argo CD chart ${ARGOCD_CHART_VERSION} already configured"
else
  mv "$MANIFESTS/argocd.yaml.tmp" "$MANIFESTS/argocd.yaml"
  log "Argo CD chart ${ARGOCD_CHART_VERSION} written; k3s installs it"
fi

log "waiting for Argo CD (first install ~3 min)"
# The CRDs appear a few seconds before the Deployments, so wait until both
# workloads exist; "rollout status" fails at once on a missing object.
for _ in $(seq 1 60); do
  kubectl -n argocd get deployment/argocd-repo-server statefulset/argocd-application-controller \
    > /dev/null 2>&1 && break
  sleep 5
done
kubectl wait --for=condition=Established crd/applications.argoproj.io --timeout=60s > /dev/null
kubectl -n argocd rollout status deployment/argocd-repo-server --timeout=600s > /dev/null
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=600s > /dev/null

# --- 5. root Application (app of apps) ------------------------------------------
kubectl apply -f - > /dev/null <<EOF
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: root
  namespace: argocd
spec:
  project: default
  source:
    repoURL: ${REPO_URL}
    targetRevision: ${TARGET_REVISION}
    path: deploy/argocd/${MATINEE_ENV}
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
EOF
log "done: Application root follows deploy/argocd/${MATINEE_ENV} on ${TARGET_REVISION}"
