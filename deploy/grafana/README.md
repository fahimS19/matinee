# grafana

Grafana on the engineer's laptop (ADR-044, #661173). It only shows data: Prometheus and Alertmanager run inside each cluster (ADR-060), so alerts and the canary analysis do not depend on the laptop.

| File | What it is |
|---|---|
| `compose.yaml` | Grafana 13.3.3, run by the Docker engine inside WSL (Ubuntu), `network_mode: host`, read-only, listens on `127.0.0.1:3000` |
| `provisioning/datasources/prometheus.yaml` | datasource **DEV** → `http://prometheus.matinee.local` (the VM's route); **PROD** → `http://localhost:9091` (SSM port forward) |
| `provisioning/dashboards/matinee.yaml` | loads every JSON file in `dashboards/` into folder *Matinee*; UI changes cannot be saved, Git is the truth |
| `dashboards/platform-overview.json` | targets up, node CPU and memory, pod restarts, RED per service, ready replicas, memory per namespace (home dashboard) |
| `dashboards/service-red.json` | one service: rate and errors by route, p50/p95/p99, requests per pod (stable / canary), container CPU and memory, restarts |
| `dashboards/rabbitmq.json` | messages ready and unacked per queue, dead-letter queues, consumers |
| `dashboards/slo.json` | booking API SLOs (#661177, ADR-063): value over the last 7 days against the objective, error budget left, burn rate now, budget over time, burn-rate alerts firing, the requests measured |

Every dashboard has an *Environment* drop-down (DEV / PROD).

## Run (in a WSL Ubuntu terminal)

```bash
cd /mnt/c/Users/BJIT/Desktop/matinee/deploy/grafana
read -rs GRAFANA_ADMIN_PASSWORD && export GRAFANA_ADMIN_PASSWORD   # only used on the first start
docker compose up -d
```

Open <http://localhost:3000> in Windows (anonymous users can view; log in as `admin` to change anything). Keep the WSL terminal open: WSL stops when it has no open session, and Grafana with it.

Stop with `docker compose down` (keeps the volume). `docker compose down -v` also deletes the stored admin password.

## PROD datasource: SSM port forward inside WSL

Grafana runs in WSL's network, so the port forward must run in WSL too (a forward started in Windows listens on Windows' own `localhost`, which WSL cannot reach). One-time setup in WSL: AWS CLI v2 and the Session Manager plugin, using the Windows credentials:

```bash
export AWS_SHARED_CREDENTIALS_FILE=/mnt/c/Users/BJIT/.aws/credentials AWS_CONFIG_FILE=/mnt/c/Users/BJIT/.aws/config
```

Then, in a second WSL terminal:

```bash
aws ssm start-session --region us-east-1 --target <instance-id> \
  --document-name AWS-StartPortForwardingSession \
  --parameters portNumber=30090,localPortNumber=9091
```

30090 is the node port of the PROD `prometheus-server` Service (`deploy/platform/monitoring/prometheus-values-prod.yaml`). The academy policy allows only this document (a port on the server itself), not `AWS-StartPortForwardingSessionToRemoteHost`. The instance ID changes after a rebuild: look it up as in `docs/06-runbook.md` §1.1 (or `terraform output instance_id`).

## Check

- DEV: <http://prometheus.matinee.local/targets> (Windows hosts file → `192.168.56.10`) lists every job as UP.
- Grafana: *Connections → Data sources → DEV / PROD → Save & test* says "Successfully queried the Prometheus API".
