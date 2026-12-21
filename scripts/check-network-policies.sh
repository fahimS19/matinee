#!/bin/sh
# Proves the NetworkPolicies and Pod Security of #661190 (ADR-071).
#
# Starts short test pods and tries a TCP connection to each target:
#   1. matinee, no label        -> every target BLOCKED (default deny)
#   2. matinee as booking-svc   -> payment, catalog, postgres, redis, rabbitmq OPEN; the rest BLOCKED
#   3. data as backup           -> postgres, mongo, S3 443 and IMDS (PROD only) OPEN; the rest BLOCKED
#   4. a root pod in matinee    -> refused by Pod Security "restricted"
# The test pods borrow a real component's label, so they get exactly its rules.
#
# Laptop (DEV):  KUBECONFIG=~/.kube/matinee-dev.yaml sh scripts/check-network-policies.sh
# PROD server:   KUBECTL="sudo k3s kubectl" sh check-network-policies.sh   (inside the SSM session)
set -eu

K=${KUBECTL:-kubectl}
# Already on both nodes (PostgreSQL and the backup Job use it); its busybox has nc.
IMAGE=postgres:18.7-alpine3.24
TARGETS="payment-svc.matinee:8080 catalog-svc.matinee:8080 postgres.data:5432 mongo.data:27017 redis.data:6379 rabbitmq.data:5672 s3.us-east-1.amazonaws.com:443 169.254.169.254:80"

# probe <namespace> <app.kubernetes.io/name label or "none">
probe() {
  ns=$1
  name=$2
  echo "== namespace $ns, pod labelled app.kubernetes.io/name=$name"
  # A pod that passes Pod Security "restricted". It waits 3 s first: kube-router
  # needs about a second to put a new pod's address into the policy rules.
  $K -n "$ns" apply -f - >/dev/null <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: np-check
  labels:
    app.kubernetes.io/name: $name
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: { type: RuntimeDefault }
  containers:
    - name: np-check
      image: $IMAGE
      env:
        - { name: TARGETS, value: "$TARGETS" }
      command:
        - sh
        - -c
        - |
          sleep 3
          # Each target gets 3 tries: the DEV VM's DNS for outside names often
          # fails, even in a namespace without any policy.
          for t in \$TARGETS; do
            result=BLOCKED
            for try in 1 2 3; do
              if nc -z -w 3 "\${t%:*}" "\${t#*:}" 2>/dev/null; then result=OPEN; break; fi
              sleep 1
            done
            printf "%-8s %s\\n" "\$result" "\$t"
          done
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: { drop: [ALL] }
EOF
  $K -n "$ns" wait --for=jsonpath='{.status.phase}'=Succeeded pod/np-check --timeout=120s >/dev/null
  $K -n "$ns" logs np-check
  $K -n "$ns" delete pod np-check --wait=false >/dev/null
  # Wait until it is gone, so the next probe can reuse the name.
  $K -n "$ns" wait --for=delete pod/np-check --timeout=60s >/dev/null 2>&1 || true
  echo
}

probe matinee none
probe matinee booking-svc
probe data backup

echo "== Pod Security: a pod without securityContext in matinee"
if $K -n matinee run np-root --image="$IMAGE" --restart=Never --command -- true 2>&1; then
  echo "ADMITTED (Pod Security enforce is not on)"
  $K -n matinee delete pod np-root --wait=false >/dev/null
else
  echo "REFUSED (as expected)"
fi
