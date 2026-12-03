#!/bin/sh
# Creates the Matinee exchanges, queues and bindings (definitions.json) through
# the RabbitMQ management API, so they exist before booking-svc publishes the
# first event (ADR-043). Importing is idempotent: objects that already exist
# with the same settings are left as they are. Runs once and exits.
#
# Needs: RABBITMQ_USER, RABBITMQ_PASSWORD, RABBITMQ_API (e.g. rabbitmq:15672),
# and the file at /definitions.json. Uses busybox wget (in the rabbitmq image).
set -eu
: "${RABBITMQ_USER:?}" "${RABBITMQ_PASSWORD:?}" "${RABBITMQ_API:?}"

# The broker may report "running" a moment before its HTTP API answers: retry.
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if wget -q -O /dev/null --header "Content-Type: application/json" \
       --post-file /definitions.json \
       "http://${RABBITMQ_USER}:${RABBITMQ_PASSWORD}@${RABBITMQ_API}/api/definitions"; then
    echo "rabbitmq definitions imported"
    exit 0
  fi
  echo "management API not ready (attempt $attempt), retrying in 3 s"
  sleep 3
done
echo "rabbitmq definitions NOT imported" >&2
exit 1
