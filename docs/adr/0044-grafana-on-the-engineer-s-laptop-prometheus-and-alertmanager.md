# ADR-044 Grafana on the engineer's laptop; Prometheus and Alertmanager stay in each cluster

- **Problem:** The PROD server has ~3.6 GiB usable and the monitoring stack was the biggest single item (~700 MiB). I also want one place to look at DEV and PROD side by side.
- **Options:** Everything in each cluster (ADR-021 as written); everything on the laptop (WSL), scraping both clusters; split: Prometheus + Alertmanager in each cluster, Grafana on the laptop.
- **Decision:** Split. Prometheus (3-day retention) and Alertmanager stay in each cluster. Grafana runs as a Docker container on the laptop (WSL), with its datasources and dashboards provisioned from files in the repo. It reads DEV Prometheus over the VM's private network (host-based `HTTPRoute` `prometheus.matinee.local`) and PROD Prometheus through an SSM port forward.
- **Why:**
  - Argo Rollouts' canary analysis queries Prometheus from inside the cluster; the EC2 server cannot reach the laptop, so Prometheus must stay in PROD.
  - Alerts must fire when the laptop is off or asleep, so Alertmanager stays in PROD (→ SNS e-mail).
  - Grafana is only a viewer: it can live anywhere, and taking it off PROD saves ~150 MiB.
  - All on the laptop would also need an SSM tunnel open all the time to scrape PROD, and the PROD history would have gaps whenever the laptop sleeps.
- **Consequences:**
  - Dashboards are only visible while the laptop runs Grafana; PROD data is still collected and alerts still fire without it.
  - PROD Prometheus stays private (ADR-030): no new public port; the SSM port forward is the same one used for Argo CD.
  - DEV and PROD dashboards are the same files, with a datasource per environment.
