#!/usr/bin/env bash
# Installs a single-node k3s with Traefik as the Gateway API controller.
# The same script builds DEV (Vagrant provisioner) and PROD (EC2 user-data): ADR-012, ADR-034, ADR-027.
# Safe to run again: every step checks the current state first.
#
# Environment variables:
#   MATINEE_ENV    dev | prod (required)
#   NODE_IP        IP address the node uses for Kubernetes traffic (required; DEV: 192.168.56.10)
#   STORAGE_PATH   folder for local-path volumes (optional; PROD: the data volume)
#
# Run as root, for example:  sudo MATINEE_ENV=dev NODE_IP=192.168.56.10 ./install-k3s.sh
set -euo pipefail

# Pinned versions. Traefik 3.7.19 is the one bundled with this k3s release, and it is built
# against Gateway API v1.6.3. The Gateway API CRDs are installed here. k3s also ships a
# chart for them (gateway-api-crd 1.7.1), but in this release it fails on every install
# and retries forever (~1.4 CPU on PROD, 11 Dec), so it is skipped below (ADR-055).
K3S_VERSION="v1.37.3+k3s1"
K3S_INSTALLER_SHA256="ed01f89fd977bf20ac1516bbebf8370bf3ddbaa55dac8aba610956a4c78cc00b"
GATEWAY_API_VERSION="v1.6.3"
GATEWAY_API_SHA256="356c2b8e286a964dc20995435659ad1095386329974793af10bbfe3eff977fe5"
# PROD only: the kubelet plugin that turns the instance role into ECR pull tokens (ADR-053).
# Release of kubernetes/cloud-provider-aws for Kubernetes 1.37; SHA-256 as published next to it.
ECR_PROVIDER_VERSION="v1.37.1"
ECR_PROVIDER_SHA256="f05b9d72cfd73782e75943d746172cbad5bc89a0e42b0cd98b784565f1bfe33e"
# k3s reads kubelet credential providers from this folder by default (no extra flag needed).
CREDENTIAL_PROVIDER_DIR=/var/lib/rancher/credentialprovider

K3S_CONFIG=/etc/rancher/k3s/config.yaml
MANIFESTS=/var/lib/rancher/k3s/server/manifests
TRAEFIK_CONFIG=$MANIFESTS/traefik-config.yaml
WORK_DIR=$(mktemp -d)
trap 'rm -rf "$WORK_DIR"' EXIT

log() { echo "[install-k3s] $*"; }
fail() { echo "[install-k3s] ERROR: $*" >&2; exit 1; }
kubectl() { k3s kubectl "$@"; }

# download URL SHA256 FILE: fetch a file and stop if its checksum is not the pinned one.
download() {
  curl -sfL --retry 3 -o "$3" "$1" || fail "download failed: $1"
  echo "$2  $3" | sha256sum --check --status || fail "checksum mismatch: $1"
}

# write_if_changed FILE: write stdin to FILE only when the content differs.
# Returns 0 when the file was written, 1 when it was already up to date.
write_if_changed() {
  local new="$WORK_DIR/new"
  cat > "$new"
  if [[ -f "$1" ]] && cmp -s "$new" "$1"; then
    return 1
  fi
  mkdir -p "$(dirname "$1")"
  install -m 0600 "$new" "$1"
}

# wait_for SECONDS DESCRIPTION COMMAND...: retry COMMAND every 5 seconds until it succeeds.
wait_for() {
  local timeout=$1 what=$2
  shift 2
  local waited=0
  until "$@" > /dev/null 2>&1; do
    (( waited >= timeout )) && fail "timed out after ${timeout}s waiting for $what"
    sleep 5
    waited=$(( waited + 5 ))
  done
  log "$what: ok"
}

# --- 1. Check the input -------------------------------------------------------
[[ $EUID -eq 0 ]] || fail "run as root"
case "${MATINEE_ENV:-}" in
  dev | prod) ;;
  *) fail "MATINEE_ENV must be dev or prod" ;;
esac
[[ -n "${NODE_IP:-}" ]] || fail "NODE_IP is required"

# Flannel must use the interface that holds NODE_IP. On the Vagrant VM the first interface
# is VirtualBox NAT (10.0.2.15), which would otherwise be picked.
NODE_IFACE=$(ip -o -4 addr show | awk -v ip="$NODE_IP" '{ split($4, a, "/"); if (a[1] == ip) print $2 }')
[[ -n "$NODE_IFACE" ]] || fail "no network interface has the address $NODE_IP"
log "environment $MATINEE_ENV, node IP $NODE_IP on $NODE_IFACE"

# --- 2. k3s settings and the Traefik values (read by k3s at start) ------------
config_changed=false
if {
  echo "node-ip: $NODE_IP"
  echo "flannel-iface: $NODE_IFACE"
  echo "tls-san:"
  echo "  - $NODE_IP"
  echo "write-kubeconfig-mode: \"0600\""
  if [[ -n "${STORAGE_PATH:-}" ]]; then
    echo "default-local-storage-path: $STORAGE_PATH"
  fi
} | write_if_changed "$K3S_CONFIG"; then
  config_changed=true
  log "wrote $K3S_CONFIG"
fi

# k3s merges these values into its bundled Traefik chart. The chart then creates the GatewayClass
# "traefik"; its own default Gateway is turned off because matinee-gateway lives in Git.
if {
  cat <<'EOF'
apiVersion: helm.cattle.io/v1
kind: HelmChartConfig
metadata:
  name: traefik
  namespace: kube-system
spec:
  valuesContent: |-
    providers:
      kubernetesGateway:
        enabled: true
    gateway:
      enabled: false
EOF
  if [[ "$MATINEE_ENV" == prod ]]; then
    cat <<'EOF'
    ports:
      web:
        http:
          redirections:
            entryPoint:
              to: websecure
              scheme: https
              permanent: true
EOF
  fi
} | write_if_changed "$TRAEFIK_CONFIG"; then
  log "wrote $TRAEFIK_CONFIG"
fi

# k3s never applies a packaged manifest that has a "<name>.skip" file next to it. Written
# before k3s first starts, so its broken Gateway API CRD chart is never created (ADR-055).
if [[ ! -f "$MANIFESTS/gateway-api-crd.yaml.skip" ]]; then
  mkdir -p "$MANIFESTS"
  touch "$MANIFESTS/gateway-api-crd.yaml.skip"
  log "k3s's own gateway-api-crd chart skipped"
fi

# PROD only: ECR credential provider. The kubelet runs it whenever it pulls an image from
# ECR; it signs the request with the instance role (role-ec2 has ECR pull), so PROD needs no
# pull Secret and no token refresh job. The kubelet reads these files only when it starts.
if [[ "$MATINEE_ENV" == prod ]]; then
  provider_bin="$CREDENTIAL_PROVIDER_DIR/bin/ecr-credential-provider"
  if ! echo "$ECR_PROVIDER_SHA256  $provider_bin" | sha256sum --check --status 2> /dev/null; then
    log "installing ecr-credential-provider $ECR_PROVIDER_VERSION"
    download "https://artifacts.k8s.io/binaries/cloud-provider-aws/${ECR_PROVIDER_VERSION}/linux/amd64/ecr-credential-provider-linux-amd64" \
      "$ECR_PROVIDER_SHA256" "$WORK_DIR/ecr-credential-provider"
    install -D -m 0755 "$WORK_DIR/ecr-credential-provider" "$provider_bin"
    config_changed=true
  fi
  if cat <<'EOF' | write_if_changed "$CREDENTIAL_PROVIDER_DIR/config.yaml"; then
apiVersion: kubelet.config.k8s.io/v1
kind: CredentialProviderConfig
providers:
  - name: ecr-credential-provider # = the binary's file name
    matchImages:
      - "*.dkr.ecr.*.amazonaws.com"
    defaultCacheDuration: "12h" # ECR tokens are valid for 12 h
    apiVersion: credentialprovider.kubelet.k8s.io/v1
EOF
    config_changed=true
    log "wrote $CREDENTIAL_PROVIDER_DIR/config.yaml"
  fi
fi

# --- 3. Install k3s (skipped when the pinned version is already installed) ---
installed_version=""
if command -v k3s > /dev/null; then
  installed_version=$(k3s --version | awk 'NR == 1 { print $3 }')
fi

if [[ "$installed_version" == "$K3S_VERSION" ]]; then
  log "k3s $K3S_VERSION already installed"
  if [[ "$config_changed" == true ]]; then
    log "k3s settings changed: restarting k3s"
    systemctl restart k3s
  fi
else
  log "installing k3s $K3S_VERSION"
  # The installer is taken from the release tag, not get.k3s.io, so it cannot change under us.
  download "https://raw.githubusercontent.com/k3s-io/k3s/${K3S_VERSION}/install.sh" \
    "$K3S_INSTALLER_SHA256" "$WORK_DIR/k3s-install.sh"
  INSTALL_K3S_VERSION="$K3S_VERSION" sh "$WORK_DIR/k3s-install.sh"
fi

wait_for 180 "Kubernetes API" kubectl get --raw=/readyz

# A cluster built before the skip file existed may still have the looping chart. Remove it
# without its uninstall step (the finalizer would run "helm uninstall", which deletes the
# CRDs and with them every Gateway and HTTPRoute), and drop its failed Helm releases.
if kubectl -n kube-system get helmchart gateway-api-crd > /dev/null 2>&1; then
  kubectl -n kube-system patch helmchart gateway-api-crd --type=merge \
    -p '{"metadata":{"finalizers":null}}' > /dev/null
  kubectl -n kube-system delete helmchart gateway-api-crd --wait=false > /dev/null
  kubectl -n kube-system delete secret -l owner=helm,name=gateway-api-crd > /dev/null
  log "removed k3s's looping gateway-api-crd chart"
fi

# --- 4. Gateway API CRDs ------------------------------------------------------
# The Traefik chart cannot create the GatewayClass until these exist; its install job
# retries on its own, so installing them right after the API is up is enough.
crd_version=$(kubectl get crd gateways.gateway.networking.k8s.io \
  -o jsonpath='{.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version}' 2> /dev/null || true)
if [[ "$crd_version" == "$GATEWAY_API_VERSION" ]]; then
  log "Gateway API CRDs $GATEWAY_API_VERSION already installed"
else
  log "installing Gateway API CRDs $GATEWAY_API_VERSION (standard channel)"
  download "https://github.com/kubernetes-sigs/gateway-api/releases/download/${GATEWAY_API_VERSION}/standard-install.yaml" \
    "$GATEWAY_API_SHA256" "$WORK_DIR/gateway-api.yaml"
  # Server-side apply: the CRDs are too large for the last-applied annotation of a client-side apply.
  kubectl apply --server-side --force-conflicts -f "$WORK_DIR/gateway-api.yaml"
fi
kubectl wait --for=condition=Established --timeout=60s \
  crd/gatewayclasses.gateway.networking.k8s.io crd/gateways.gateway.networking.k8s.io \
  crd/httproutes.gateway.networking.k8s.io

# --- 5. Wait for a working node and gateway controller ------------------------
NODE_NAME=$(hostname | tr '[:upper:]' '[:lower:]')
wait_for 180 "node $NODE_NAME registered" kubectl get node "$NODE_NAME"
kubectl wait --for=condition=Ready --timeout=180s "node/$NODE_NAME"
wait_for 300 "Traefik deployment created" kubectl -n kube-system get deployment traefik
kubectl -n kube-system rollout status deployment/traefik --timeout=300s
wait_for 300 "GatewayClass traefik created" kubectl get gatewayclass traefik
kubectl wait --for=condition=Accepted --timeout=120s gatewayclass/traefik

# --- 6. PROD only: self-signed certificate for the Gateway's HTTPS listener ---
if [[ "$MATINEE_ENV" == prod ]]; then
  kubectl create namespace platform --dry-run=client -o yaml | kubectl apply -f -
  if kubectl -n platform get secret matinee-tls > /dev/null 2>&1; then
    log "Secret platform/matinee-tls already exists"
  else
    # The public IP changes on every start (no Elastic IP), so the certificate names no IP:
    # the browser warns either way (ADR-027). The key stays on the node, never in Git.
    # Its one name is Traefik's in-cluster address, so the data-generator can call the
    # gateway over HTTPS and still verify the certificate (ADR-053). CA:FALSE and the key
    # usages are spelled out because Python 3.13+ checks certificates strictly.
    cat > "$WORK_DIR/tls.cnf" <<'EOF'
[req]
prompt = no
distinguished_name = dn
x509_extensions = ext
[dn]
CN = matinee
[ext]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
subjectAltName = DNS:traefik.kube-system.svc.cluster.local
EOF
    openssl req -x509 -newkey rsa:2048 -nodes -days 365 -config "$WORK_DIR/tls.cnf" \
      -keyout "$WORK_DIR/tls.key" -out "$WORK_DIR/tls.crt" 2> /dev/null
    kubectl -n platform create secret tls matinee-tls \
      --cert="$WORK_DIR/tls.crt" --key="$WORK_DIR/tls.key"
    log "created Secret platform/matinee-tls"
  fi
  # The public half only, as a ConfigMap the data-generator mounts and trusts (SSL_CERT_FILE).
  # Namespace matinee is created here already; Argo CD adds its labels later.
  kubectl -n platform get secret matinee-tls -o jsonpath='{.data.tls\.crt}' | base64 -d > "$WORK_DIR/ca.crt"
  kubectl create namespace matinee --dry-run=client -o yaml | kubectl apply -f - > /dev/null
  kubectl -n matinee create configmap matinee-gateway-ca --from-file=ca.crt="$WORK_DIR/ca.crt" \
    --dry-run=client -o yaml | kubectl apply -f - > /dev/null
  log "ConfigMap matinee/matinee-gateway-ca up to date"
fi

log "done: k3s $K3S_VERSION, GatewayClass traefik accepted"
