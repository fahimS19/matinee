#!/usr/bin/env bash
# Starts Jenkins on the DEV VM with Docker Compose (ADR-015, #661152).
# Vagrant runs it as root after uploading two folders:
#   /tmp/matinee-jenkins          this folder (ci/jenkins) from the repo
#   /tmp/matinee-jenkins-secrets  the secret files from the laptop's
#                                 %USERPROFILE%\.matinee\jenkins (never in Git)
# Safe to run again ("vagrant provision --provision-with jenkins-files,jenkins-secrets,jenkins").
set -euo pipefail

SRC=/tmp/matinee-jenkins
SECRETS_SRC=/tmp/matinee-jenkins-secrets
APP_DIR=/opt/matinee/jenkins
SECRETS_DIR=/opt/matinee/jenkins-secrets
JENKINS_UID=1000 # the jenkins user inside the official image
NODE_IP=192.168.56.10
REQUIRED="admin-password aws-access-key-id aws-secret-access-key git-deploy-key"

log() { echo "[install-jenkins] $*"; }
fail() { echo "[install-jenkins] ERROR: $*" >&2; exit 1; }
kubectl() { k3s kubectl "$@"; }

[[ -d "$SRC" ]] || fail "$SRC is missing (the jenkins-files provisioner uploads it)"
if [[ ! -d "$SECRETS_SRC" ]]; then
  log "no secret files uploaded (%USERPROFILE%\\.matinee\\jenkins missing on the laptop): Jenkins not started"
  exit 0
fi

# 1. Configuration files from the repo.
mkdir -p "$APP_DIR"
cp -r "$SRC"/. "$APP_DIR"/

# 2. Secret files: readable only by the jenkins user of the container. Windows
#    may have added CR characters; single-line values also lose the final newline.
install -d -m 0700 -o "$JENKINS_UID" -g "$JENKINS_UID" "$SECRETS_DIR"
for name in $REQUIRED; do
  [[ -s "$SECRETS_SRC/$name" ]] || fail "secret file $name is missing or empty"
  if [[ "$name" == git-deploy-key ]]; then
    tr -d '\r' < "$SECRETS_SRC/$name" > "$SECRETS_DIR/$name"
  else
    tr -d '\r\n' < "$SECRETS_SRC/$name" > "$SECRETS_DIR/$name"
  fi
done

# 3. Kubeconfig for the ServiceAccount that may only renew Secret ecr-pull.
kubectl apply -f "$APP_DIR/kubernetes/ecr-pull-access.yaml" > /dev/null
for _ in $(seq 1 30); do
  token=$(kubectl -n matinee get secret jenkins-ecr-pull-token -o jsonpath='{.data.token}' 2>/dev/null || true)
  [[ -n "$token" ]] && break
  sleep 2
done
[[ -n "$token" ]] || fail "the ServiceAccount token was not created"
ca=$(kubectl -n matinee get secret jenkins-ecr-pull-token -o jsonpath='{.data.ca\.crt}')
cat > "$SECRETS_DIR/kubeconfig" <<EOF
apiVersion: v1
kind: Config
clusters:
  - name: matinee-dev
    cluster:
      server: https://${NODE_IP}:6443
      certificate-authority-data: ${ca}
users:
  - name: jenkins-ecr-pull
    user:
      token: $(echo "$token" | base64 -d)
contexts:
  - name: jenkins-ecr-pull
    context: {cluster: matinee-dev, user: jenkins-ecr-pull, namespace: matinee}
current-context: jenkins-ecr-pull
EOF
chown -R "$JENKINS_UID:$JENKINS_UID" "$SECRETS_DIR"
chmod 0400 "$SECRETS_DIR"/*
rm -rf "$SRC" "$SECRETS_SRC"

# 4. Start (or update) Jenkins. --build rebuilds the image when the Dockerfile,
#    plugins.txt or casc.yaml changed; otherwise the cached image is reused.
echo "DOCKER_GID=$(getent group docker | cut -d: -f3)" > "$APP_DIR/.env"
log "building and starting Jenkins (first time ~5 min)"
docker compose --project-directory "$APP_DIR" up -d --build --quiet-pull

up=false
for _ in $(seq 1 60); do
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:8081/login" || true)
  if [[ "$code" == 200 ]]; then up=true; break; fi
  sleep 5
done
[[ "$up" == true ]] || fail "Jenkins did not answer on port 8081 within 5 minutes (docker compose -f $APP_DIR/docker-compose.yml logs)"

# 5. Start both jobs once: the first branch scan should not wait 5 minutes, and
#    the pull Secret is needed now, not in 6 h.
#    Jenkins wants a CSRF crumb, tied to a session cookie, with every POST. The
#    password goes to curl on stdin (-K -), so it never shows in a process list.
jar=$(mktemp)
trap 'rm -f "$jar"' EXIT
jenkins_curl() { # $1 = URL path, rest = extra curl options
  local path=$1; shift
  printf 'user = "admin:%s"\n' "$(cat "$SECRETS_DIR/admin-password")" |
    curl -fsS -K - -b "$jar" -c "$jar" "$@" "http://localhost:8081$path"
}
crumb=$(jenkins_curl /crumbIssuer/api/json | sed -n 's/.*"crumb":"\([^"]*\)".*/\1/p')
[[ -n "$crumb" ]] || fail "could not get a CSRF crumb from Jenkins"
# For the multibranch job "matinee", "build" means "scan the branches now".
for job in matinee refresh-ecr-pull-secret; do
  jenkins_curl "/job/$job/build" -X POST -H "Jenkins-Crumb: $crumb" -o /dev/null
  log "started job $job"
done
log "Jenkins is up: http://${NODE_IP}:8081 (user admin)"
