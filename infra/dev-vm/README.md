# DEV VM

One Ubuntu 24.04 VM on the laptop with single-node k3s, built only from this folder (ADR-010). The `Vagrantfile` creates the VM and runs [`../bootstrap/install-k3s.sh`](../bootstrap/install-k3s.sh) with `MATINEE_ENV=dev`, the same script PROD uses (ADR-012).

| Setting | Value |
|---|---|
| Box | `bento/ubuntu-24.04` `202510.26.0` (pinned) |
| Provider | VirtualBox (runs on top of Hyper-V on this laptop) |
| CPU / RAM | 4 vCPU / 7 GiB (ADR-046) |
| Address | `192.168.56.10` (host-only network), hostname `matinee-dev` |
| Synced folder | none (the provisioner uploads the script) |

Needs Vagrant and VirtualBox on Windows. The VM takes 7 GiB of the laptop's 16 GB, so stop other VMs (and Docker Desktop if memory is short) while it runs.

## Build, rebuild, stop

Run in this folder:

```powershell
vagrant up                      # create and provision (first time downloads the box, ~1 GB)
vagrant provision               # run install-k3s.sh again (safe)
vagrant halt                    # stop; vagrant up starts it again
vagrant destroy -f; vagrant up  # rebuild from nothing
```

## kubectl from the laptop

The kubeconfig contains the cluster's admin key, so it is kept in your user folder, never in the repo.

```powershell
New-Item -ItemType Directory -Force "$HOME\.kube" | Out-Null
vagrant ssh -c "sudo cat /etc/rancher/k3s/k3s.yaml" | ForEach-Object { $_ -replace '127.0.0.1', '192.168.56.10' } | Out-File -Encoding ascii "$HOME\.kube\matinee-dev.yaml"
$env:KUBECONFIG = "$HOME\.kube\matinee-dev.yaml"
kubectl get nodes -o wide
```

Repeat the copy after every rebuild: a new VM has a new cluster key.

## Names for the browser

Once, in an **administrator** PowerShell, point the DEV host names at the VM:

```powershell
Add-Content -Path C:\Windows\System32\drivers\etc\hosts -Value "192.168.56.10 matinee.local argocd.matinee.local prometheus.matinee.local mailpit.matinee.local"
```

`curl.exe http://matinee.local` answers `404 page not found` from Traefik until the Gateway and routes are deployed.
