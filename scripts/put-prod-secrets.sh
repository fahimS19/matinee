#!/usr/bin/env bash
# Writes the PROD secret values into the SSM parameters that Terraform created
# with the placeholder "change-me" (infra/terraform/prod/ssm.tf; ADR-020, ADR-053).
# External Secrets in PROD copies them into Kubernetes Secrets.
#
# Run it in Git Bash from anywhere in the repo, with the engineer's AWS profile:
#   MSYS_NO_PATHCONV=1 scripts/put-prod-secrets.sh
# (MSYS_NO_PATHCONV=1 stops Git Bash from turning /trainee-30246/... into a
# Windows path.)
#
# Input (git-ignored, made by scripts/new-local-secrets.ps1): .env and
# keys/jwt-{private,public}.pem, the same values DEV seals. Not written here:
# databricks-token (Phase 3) and github-deploy-key-argocd (already set, ADR-051).
#
# Values go through files in a temporary folder (deleted at the end), never on
# the command line, so they do not show up in the process list; nothing secret
# is printed, only the parameter names and their new version.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"
PREFIX=/trainee-30246/matinee
REGION=us-east-1

[[ -s .env ]] || { echo ".env is missing (scripts/new-local-secrets.ps1)" >&2; exit 1; }
[[ -s keys/jwt-private.pem && -s keys/jwt-public.pem ]] || { echo "keys/ is missing" >&2; exit 1; }

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# value KEY: the value of KEY in .env (CR removed, in case Windows added one).
value() {
  local v
  v=$(grep -E "^$1=" .env | head -1 | cut -d= -f2- | tr -d '\r')
  [[ -n "$v" ]] || { echo "$1 is not set in .env" >&2; exit 1; }
  printf '%s' "$v"
}

# put PARAMETER FILE: overwrite one SecureString parameter with the file's content.
# The AWS CLI on Windows needs a Windows path after file://.
put() {
  local version
  version=$(aws ssm put-parameter --region "$REGION" --name "$PREFIX/$1" \
    --type SecureString --overwrite --value "file://$(cygpath -m "$2")" \
    --query Version --output text)
  echo "$PREFIX/$1 -> version $version"
}

# put_env PARAMETER KEY: a password from .env.
put_env() {
  value "$2" > "$TMP/$1"
  put "$1" "$TMP/$1"
}

put_env postgres-password POSTGRES_PASSWORD
put_env user-svc-db-password USER_SVC_DB_PASSWORD
put_env booking-svc-db-password BOOKING_SVC_DB_PASSWORD
put_env payment-svc-db-password PAYMENT_SVC_DB_PASSWORD
put_env etl-reader-db-password ETL_READER_DB_PASSWORD
put_env mongo-root-password MONGO_ROOT_PASSWORD
put_env catalog-svc-db-password CATALOG_SVC_DB_PASSWORD
put_env redis-password REDIS_PASSWORD
put_env rabbitmq-password RABBITMQ_PASSWORD
put jwt-private-key keys/jwt-private.pem
put jwt-public-key keys/jwt-public.pem
