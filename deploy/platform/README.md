# deploy/platform

Cluster-wide pieces that are not one of our services: namespaces, the gateway, Argo Rollouts, Mailpit (DEV) and the data stores of namespace `data` (ADR-013, ADR-047). The NetworkPolicies of `matinee` and `data` live with the namespaces (#661190, ADR-071).

| Folder | What |
|---|---|
| `namespaces/` | `base`: namespaces `matinee` (gateway access label) and `data`, both with Pod Security `restricted` enforced (`v1.37`), and their NetworkPolicies (`network-policies-matinee.yaml`, `network-policies-data.yaml`: default deny, DNS, one policy per component; ADR-071; proof `scripts/check-network-policies.sh`); `dev`: + default ServiceAccount of `matinee` with `imagePullSecrets: ecr-pull`; `prod`: base only |
| `gateway/` | `matinee-gateway` in namespace `platform`: `base` listener http; `prod` adds https with `matinee-tls` |
| `argo-rollouts/` | Argo Rollouts v1.10.2 release manifest, image pinned by digest, requests/limits (memory 96/256 MiB with the plugin); `traffic-router-plugin.yaml` registers the Gateway API plugin v0.18.0 as `file:///plugin-src/gatewayapi`; an init container copies it from the plugin's image (pinned by digest) into an emptyDir, so the controller downloads nothing at start (ADR-061); apply with `--server-side` (CRDs too large for client-side) |
| `canary-analysis/` | Application `canary-analysis` (both clusters, wave 1, ADR-061): AnalysisTemplates `http-canary` (5xx share ≤ 5 %, p95 ≤ 2.5 s) and `notification-canary` (failed share ≤ 5 %) on the canary pods only, judged from 20 requests in 2 min; Role/RoleBinding `argo-rollouts-gatewayapi` (HTTPRoutes in `matinee` only) |
| `mailpit/` | DEV only: Mailpit (SMTP 1025, UI 8025) in namespace `matinee` + HTTPRoute `mailpit.matinee.local` |
| `monitoring/` | values for the `prometheus` chart 31.3.1 (Application `monitoring`, namespace `monitoring`, ADR-060): `prometheus-values.yaml` (both clusters: retention 7 d / 1 GB, scrape jobs, limits, Alertmanager, kube-state-metrics, node-exporter), `prometheus-values-prod.yaml` (node port 30090 for the SSM port forward; the policy allows only `AWS-StartPortForwardingSession`; Alertmanager receiver SNS `-sns-alerts`, label `env: prod`), `prometheus-values-dev.yaml` (receiver Mailpit, label `env: dev`); the 10 alert rules and the route are in the shared file (#661176, ADR-062), each with a `runbook_url` to its entry in `docs/06-runbook.md` §7 (#661197); `dev/` HTTPRoute `prometheus.matinee.local` |
| `backup/` | PROD only (Application `backup`, wave 1, ADR-070): CronJob `backup` in `data`, 18:30 Mon–Fri; `pg_dump` + `mongodump` into an emptyDir, then `amazon/aws-cli` copies it to `s3://trainee-30246-matinee-s3-backup/{postgres,mongo}/date=YYYY-MM-DD/`. Run now: `kubectl -n data create job --from=cronjob/backup backup-manual-1`. Suspended CronJob `restore` (ADR-072): `kubectl -n data create job --from=cronjob/restore restore-1` restores every store from the newest backup; one store or another day: see the comment at the top of `restore-cronjob.yaml` |
| `data/` | kustomization that pulls in the four stores below (the namespace is in `namespaces/`) |
| `postgres/` | StatefulSet + headless Service; `init-databases.sh` (databases and logins, also used by compose) |
| `mongo/` | StatefulSet + headless Service; `init-catalog-user.js` (catalog_svc login, also used by compose) |
| `redis/` | StatefulSet + headless Service; no volume (holds are temporary, ADR-007) |
| `rabbitmq/` | StatefulSet + headless Service + Job `rabbitmq-import-definitions`; `rabbitmq.conf`, `definitions.json`, `import-definitions.sh` (also used by compose) |
| `../compose/` | compose-only gateway routes |

Each store has its own `kustomization.yaml` because Kustomize reads files (here: the init files, turned into ConfigMaps) only from inside the kustomization's own folder.

## Data stores

| Store | Image | Address inside the cluster | Volume (local-path) | Memory request / limit |
|---|---|---|---|---|
| PostgreSQL | `postgres:18.7-alpine3.24` | `postgres.data.svc.cluster.local:5432` | 2Gi at `/var/lib/postgresql` | 128 / 256 MiB |
| MongoDB | `mongo:8.0.38-noble` | `mongo.data.svc.cluster.local:27017` | 1Gi at `/data/db` | 256 / 384 MiB |
| Redis | `redis:8.12.0-alpine3.23` | `redis.data.svc.cluster.local:6379` | none | 32 / 64 MiB |
| RabbitMQ | `rabbitmq:4.4.1-management-alpine` | `rabbitmq.data.svc.cluster.local:5672` (AMQP), `:15672` (HTTP API, UI) | 1Gi at `/var/lib/rabbitmq` | 128 / 256 MiB |

Every pod runs as the image's own non-root user, with a read-only root filesystem, no capabilities and the RuntimeDefault seccomp profile (Pod Security Standard `restricted`, enforced on the namespace since #661190). Probes are a TCP connect or a tiny CLI (`pg_isready`, `redis-cli`): `mongosh` and `rabbitmq-diagnostics` would start a Node.js or Erlang VM inside the pod's memory limit on every probe.

The init files run **only on an empty volume** (first start). Changing a password later needs an `ALTER ROLE` / `db.changeUserPassword` by hand, or deleting the PVC (data lost).

## Secrets (DEV)

PROD (#661155, ADR-053): `secrets/prod/` holds `ClusterSecretStore aws-ssm` and 12 `ExternalSecret`s; External Secrets copies `/trainee-30246/matinee/<name>` from SSM into the same Secret names and keys as DEV. Set or change a value with `MSYS_NO_PATHCONV=1 scripts/put-prod-secrets.sh` (Git Bash); the Secrets follow within an hour (or at once with `kubectl annotate externalsecret <name> force-sync=$(date +%s) --overwrite`).

Since #661154 the DEV Secrets are SealedSecrets in `secrets/dev/` (ADR-020, ADR-052). After changing `.env` or `keys/`, run `scripts/seal-dev-secrets.sh` in Git Bash and commit the two files; Argo CD syncs them and the Sealed Secrets controller turns them into the Secrets below. The commands below are how the Secrets were made by hand before (#661146), kept for a cluster without Argo CD.

The passwords are the ones in the git-ignored `.env` that `scripts/new-local-secrets.ps1` made for compose. Load them in PowerShell from the repository root, then create one Secret per store. The values never appear in a file or in the shell history (only the variable names do). Safe to run again (`apply` updates).

```powershell
$env:KUBECONFIG = "$HOME\.kube\matinee-dev.yaml"
$e = @{}; Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $e[$k] = $v }
kubectl apply -k deploy/platform/namespaces/dev

kubectl -n data create secret generic postgres-passwords --dry-run=client -o yaml `
  --from-literal=POSTGRES_PASSWORD=$($e.POSTGRES_PASSWORD) `
  --from-literal=USER_SVC_DB_PASSWORD=$($e.USER_SVC_DB_PASSWORD) `
  --from-literal=BOOKING_SVC_DB_PASSWORD=$($e.BOOKING_SVC_DB_PASSWORD) `
  --from-literal=PAYMENT_SVC_DB_PASSWORD=$($e.PAYMENT_SVC_DB_PASSWORD) `
  --from-literal=ETL_READER_DB_PASSWORD=$($e.ETL_READER_DB_PASSWORD) | kubectl apply -f -
kubectl -n data create secret generic mongo-passwords --dry-run=client -o yaml `
  --from-literal=MONGO_ROOT_PASSWORD=$($e.MONGO_ROOT_PASSWORD) `
  --from-literal=CATALOG_SVC_DB_PASSWORD=$($e.CATALOG_SVC_DB_PASSWORD) | kubectl apply -f -
kubectl -n data create secret generic redis-password --dry-run=client -o yaml `
  --from-literal=REDIS_PASSWORD=$($e.REDIS_PASSWORD) | kubectl apply -f -
kubectl -n data create secret generic rabbitmq-password --dry-run=client -o yaml `
  --from-literal=RABBITMQ_PASSWORD=$($e.RABBITMQ_PASSWORD) | kubectl apply -f -
```

The Secret names and keys stay the same when #661154 replaces these commands with sealed secrets in Git. Namespace `matinee` has its own copies (one Secret per service login, plus `redis-password`, `rabbitmq-password`, `jwt-private-key`, `jwt-public-key`; see ARCHITECTURE.md §3.1).

## Apply

```powershell
kubectl apply -k deploy/platform/data
kubectl -n data wait --for=condition=Ready pod -l 'app.kubernetes.io/component!=job' --timeout=420s
kubectl -n data wait --for=condition=complete job/rabbitmq-import-definitions --timeout=300s
kubectl -n data get pods,pvc,svc,jobs
```

Expected: `postgres-0`, `mongo-0`, `redis-0`, `rabbitmq-0` Ready (the first start pulls the images, about 2 minutes each on the VM), three PVCs Bound, Job `rabbitmq-import-definitions` Complete. The Job's first pods usually fail with `bad address`: the headless name has no DNS record until the broker is Ready. Kubernetes retries the Job (`backoffLimit: 6`).

Probes: a `startupProbe` gives each stateful pod up to 5 minutes for its first start before liveness counts. A restart in the middle of the init would leave a non-empty volume, and the init script would never run again. There is no `fsGroup`: it would rewrite file permissions on every restart, which breaks RabbitMQ's `.erlang.cookie` (must be owner-only). local-path folders are already writable for any user.

To re-run the import (e.g. after changing `definitions.json`): `kubectl -n data delete job rabbitmq-import-definitions`, then apply again. A Job's pod template cannot be changed in place. Ordering it before booking-svc comes with Argo CD sync waves (#661154).

## Checks

Windows PowerShell 5.1 drops double quotes inside arguments to `kubectl`, so these commands use only single quotes (`''` inside a PowerShell string). The `$...` variables are expanded by the shell in the pod, from the pod's own environment, so no password is typed.

```powershell
# PostgreSQL: three databases owned by their logins, etl_reader; isolation
kubectl -n data exec postgres-0 -- psql -U postgres -c '\l' -c '\du'
kubectl -n data exec postgres-0 -- sh -c 'PGPASSWORD=$USER_SVC_DB_PASSWORD psql -h 127.0.0.1 -U user_svc -d users -tAc ''select current_user'''   # user_svc
kubectl -n data exec postgres-0 -- sh -c 'PGPASSWORD=$USER_SVC_DB_PASSWORD psql -h 127.0.0.1 -U user_svc -d bookings -tAc ''select 1'''          # FATAL: permission denied

# MongoDB: catalog_svc works on catalog, nothing else
kubectl -n data exec mongo-0 -- sh -c 'mongosh --quiet -u catalog_svc -p $CATALOG_SVC_DB_PASSWORD --authenticationDatabase catalog 127.0.0.1/catalog --eval ''db.runCommand({ping:1}).ok'''   # 1
kubectl -n data exec mongo-0 -- sh -c 'mongosh --quiet -u catalog_svc -p $CATALOG_SVC_DB_PASSWORD --authenticationDatabase catalog 127.0.0.1/catalog --eval ''db.adminCommand({usersInfo:1})'''   # not authorized on admin

# RabbitMQ: exchanges and queues from definitions.json
kubectl -n data exec rabbitmq-0 -- rabbitmqctl -q list_exchanges name type
kubectl -n data exec rabbitmq-0 -- rabbitmqctl -q list_queues name type durable arguments

# Redis: password required
kubectl -n data exec redis-0 -- redis-cli ping                          # PONG (REDISCLI_AUTH is set in the pod)
kubectl -n data exec redis-0 -- env -u REDISCLI_AUTH redis-cli ping     # NOAUTH

kubectl top pods -n data
```

### Data survives deleting a pod

The StatefulSet recreates a deleted pod with the same name and the same PVC. Redis is the exception by design. Write a marker into each store, delete the pods, read the markers back, then remove them:

```powershell
kubectl -n data exec postgres-0 -- psql -U postgres -c 'create table persist_check(note text)' -c 'insert into persist_check values (current_timestamp::text)'
kubectl -n data exec mongo-0 -- sh -c 'mongosh --quiet -u catalog_svc -p $CATALOG_SVC_DB_PASSWORD --authenticationDatabase catalog 127.0.0.1/catalog --eval ''db.persist_check.insertOne({_id:1, at:new Date()})'''
# one persistent message into the quorum queue (\042 = a double quote, written by the pod's shell)
kubectl -n data exec rabbitmq-0 -- sh -c 'printf ''{\042properties\042:{\042delivery_mode\042:2},\042routing_key\042:\042booking.confirmed\042,\042payload\042:\042persist-check\042,\042payload_encoding\042:\042string\042}'' > /tmp/m.json; wget -qO- --header Content-Type:application/json --post-file /tmp/m.json http://matinee:$RABBITMQ_DEFAULT_PASS@127.0.0.1:15672/api/exchanges/%2F/matinee.events/publish'

kubectl -n data delete pod postgres-0 mongo-0 rabbitmq-0
kubectl -n data wait --for=condition=Ready pod -l 'app.kubernetes.io/component!=job' --timeout=300s

kubectl -n data exec postgres-0 -- psql -U postgres -c 'table persist_check'
kubectl -n data exec mongo-0 -- sh -c 'mongosh --quiet -u catalog_svc -p $CATALOG_SVC_DB_PASSWORD --authenticationDatabase catalog 127.0.0.1/catalog --eval ''db.persist_check.find().toArray()'''
kubectl -n data exec rabbitmq-0 -- rabbitmqctl -q list_queues name messages      # booking.confirmed queue: 1

# clean up
kubectl -n data exec postgres-0 -- psql -U postgres -c 'drop table persist_check'
kubectl -n data exec mongo-0 -- sh -c 'mongosh --quiet -u catalog_svc -p $CATALOG_SVC_DB_PASSWORD --authenticationDatabase catalog 127.0.0.1/catalog --eval ''db.persist_check.drop()'''
kubectl -n data exec rabbitmq-0 -- rabbitmqctl -q purge_queue notification.booking-confirmed
```
