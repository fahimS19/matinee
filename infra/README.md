# infra

Everything that builds the machines and the cluster. Details and reasons: [ARCHITECTURE.md §3](../docs/ARCHITECTURE.md#3-environments), ADR-010, ADR-011, ADR-012.

| Folder | What it is | Used by |
|---|---|---|
| `bootstrap/` | `install-k3s.sh`: installs k3s with Traefik as the Gateway API controller (PROD: + ECR credential provider, gateway certificate); `install-argocd.sh`: Argo CD + root app | DEV Vagrant provisioners, PROD EC2 user-data |
| `dev-vm/` | `Vagrantfile` for the DEV VM; how to reach it from the laptop: [dev-vm/README.md](dev-vm/README.md) | `vagrant up` on the laptop |
| `terraform/state-bootstrap/` | state and data-raw S3 buckets, local state: [state-bootstrap/README.md](terraform/state-bootstrap/README.md) | `terraform apply`, once |
| `terraform/prod/` | network, server, volumes, IAM roles; ECR and SSM next (W2); S3 state: [prod/README.md](terraform/prod/README.md) | `terraform apply` |

## install-k3s.sh

Run as root on Ubuntu 24.04. Running it again is safe: it skips what is already in place.

```sh
sudo MATINEE_ENV=dev NODE_IP=192.168.56.10 ./install-k3s.sh
```

| Variable | Required | Meaning |
|---|---|---|
| `MATINEE_ENV` | yes | `dev` or `prod`. `prod` also creates the self-signed Secret `platform/matinee-tls` (only if missing) and turns on the HTTP → HTTPS redirect |
| `NODE_IP` | yes | IP the node uses for Kubernetes traffic; flannel uses the interface that holds it |
| `STORAGE_PATH` | no | folder for local-path volumes (PROD: the data volume) |

What it does, in order:

1. Writes `/etc/rancher/k3s/config.yaml` (node IP, flannel interface, TLS SAN) and the Traefik `HelmChartConfig` (Gateway API provider on, the chart's default Gateway off) into the k3s manifests folder. Each file is written only when its content changed; a changed k3s config restarts k3s.
2. Installs k3s `v1.37.3+k3s1` from the installer of that release tag (SHA-256 checked), unless that version is already installed.
3. Installs the Gateway API `v1.6.3` standard CRDs (SHA-256 checked), unless that version is already there. Traefik needs them to create the GatewayClass. k3s's own `gateway-api-crd` chart is skipped (`gateway-api-crd.yaml.skip`, written before k3s starts) and removed from older clusters, because in k3s v1.37.3 it fails and retries forever (ADR-055).
4. Waits for the node to be Ready, Traefik to roll out and GatewayClass `traefik` to be Accepted.

Check:

```sh
sudo k3s kubectl get nodes -o wide
sudo k3s kubectl get gatewayclass
```

Lint: `docker run --rm -v "$PWD/infra/bootstrap:/mnt:ro" koalaman/shellcheck:v0.10.0 /mnt/install-k3s.sh`
