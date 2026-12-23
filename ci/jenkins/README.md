# Jenkins (DEV VM)

Jenkins checks every change and pushes the images to ECR (ADR-015, #661152, #661168). It runs in Docker Compose on the DEV VM, outside k3s, at http://192.168.56.10:8081 (user `admin`). Everything it knows comes from this folder at every start (Configuration as Code); nothing is set up in its UI.

| File | What it does |
|---|---|
| `Dockerfile` | Official Jenkins LTS (pinned by digest) + Docker CLI/buildx, AWS CLI, kubectl (all pinned) + the plugins |
| `plugins.txt` | Plugin versions |
| `casc.yaml` | Admin user, credentials (read from secret files), GitHub host key, the two jobs (`services`, `refresh-ecr-pull-secret`) |
| `docker-compose.yml` | Port 8081, `jenkins_home` volume, Docker socket, secret files |
| `install-jenkins.sh` | Run by Vagrant: copies the files and secrets to `/opt/matinee/`, makes the kubeconfig, `docker compose up -d --build` |
| `kubernetes/ecr-pull-access.yaml` | ServiceAccount that may only renew Secret `ecr-pull` in namespace `matinee` and read Argo CD Applications in `argocd` (ADR-058) |
| `../pipelines/services.Jenkinsfile` | Job `services`, on `main` only: gitleaks, then lint, unit tests, Semgrep, build, Trivy and push to ECR for each changed component (ADR-057) |
| `../pipelines/ecr-pull-secret.Jenkinsfile` | Job `refresh-ecr-pull-secret`: every 6 h and before every Deploy to DEV, renew `ecr-pull` (ECR tokens last 12 h) |

## Pipeline (job `services`, ADR-057)

One pipeline job runs `ci/pipelines/services.Jenkinsfile` for every new commit on `main`; other branches are not built. It polls GitHub every 5 minutes (GitHub cannot reach the laptop, so no webhooks). The build page shows each stage as a column (Stage View plugin).

| Step | Runs | Fails the build when |
|---|---|---|
| Find changed components | components whose tag (last commit of the folder) is not in ECR are built; components whose tag is in ECR but not in the PROD overlay are promoted again without a build (ADR-067) | — |
| gitleaks v8.30.1 | once, over the commits since the last successful build (all history the first time); settings in `/.gitleaks.toml` | any secret is found |
| Lint + unit tests | per component, in its Dockerfile's base image: Go `gofmt -l`, `go vet`, `go test`; Node `npm ci`, `npm run lint`, `npm test`; Python `ruff check`, `ruff format --check`, `pytest` | a linter or test fails |
| Semgrep 1.189.0 | per component, rule set `p/default` | a rule marked ERROR matches |
| docker build | per component, image `matinee-ci/<name>:<tag>` on the VM | the build fails |
| Trivy 0.77.0 | per component, on the saved image | a HIGH or CRITICAL finding that has a fixed version (`--ignore-unfixed --exit-code 1`); the table is printed and kept as a build artifact `trivy-<name>-<tag>.txt`; accepted exceptions go in `.trivyignore` with a reason (ADR-066) |
| Push to ECR | per component, after all its checks | the push fails |
| Deploy to DEV (ADR-058) | once for the pushed and the not-yet-promoted components: run `refresh-ecr-pull-secret` (the token may have expired while the VM was off), commit `refs #<ticket> deploy dev …` to `main` (deploy key), wait for the Argo CD Applications to show the new image Synced + Healthy (CronJobs: Synced + Healthy at the DEV commit), smoke tests through the DEV gateway | push rejected, an Application Degraded for 3 checks in a row (~45 s; the log shows the state, the commands to see why and the retry command, `docs/06-runbook.md` §11), not healthy within 15 min, or a smoke test gets the wrong status code (ADR-074) |
| Approve PROD | `input` "Deploy … to PROD?" | no answer within 30 min, or Abort (build aborted, PROD unchanged) |
| Deploy to PROD | commit the same tags to the prod overlays; Argo CD in PROD syncs by itself | push rejected |

Jenkins' own deploy commits start the next build, which runs gitleaks and builds nothing. Promotion follows only a push: after a build that stopped between push and PROD, set the tag in the overlay by hand (same commit format).

Each tool runs in a throw-away container that sees only this build's workspace (`/work`) and the tool cache `ci-cache` (`/cache`), both folders of the volume `matinee-ci_jenkins_home`, never the rest of Jenkins home.

A secret found by gitleaks fails every later build too (the range starts at the last successful build): rotate it, then add its fingerprint to `/.gitleaksignore` with a comment. The log prints each finding with the secret redacted and a `Fingerprint:` line (`<commit>:<file>:<rule>:<line>`); the planted test key of 15 Dec is the first entry.

Jobs that left `casc.yaml` stay until deleted once in the UI (job → Delete Pipeline): `build-all-images` (before #661168) and the multibranch `matinee` (first try of #661168).

A job that `casc.yaml` creates for the first time is written to disk but does not appear in the UI until Jenkins restarts once more (seen with `matinee` on 14 Dec and `services` on 15 Dec): after adding a job, run `docker restart matinee-ci-jenkins-1` on the VM, then start it with Build Now.

## Image tags

Each component's tag is the 7-character id of the **last commit that changed its folder** (`services/<name>` or `tools/data-generator`). If that tag is already in ECR (tags are immutable), the component is skipped, so a commit that changes only docs pushes nothing. `data-export` has no code yet (Phase 3), so its repository stays empty.

## Secrets (never in Git)

The VM gets them from the laptop folder `%USERPROFILE%\.matinee\jenkins\` (ADR-051). One value per file, no extra spaces:

| File | Value |
|---|---|
| `admin-password` | Jenkins `admin` password (choose one) |
| `aws-access-key-id` | Access key id of IAM user `trainee-30246-matinee-user-ci` |
| `aws-secret-access-key` | Its secret access key |
| `git-deploy-key` | Private key of the `jenkins` deploy key (copy of `%USERPROFILE%\.matinee\deploy-key-jenkins`) |

Create them in PowerShell (writes files without a BOM and prints nothing secret):

```powershell
$dir = "$HOME\.matinee\jenkins"; New-Item -ItemType Directory -Force $dir | Out-Null
$utf8 = New-Object System.Text.UTF8Encoding($false)
# CI user access key: created here, written straight to the two files
$k = aws iam create-access-key --user-name trainee-30246-matinee-user-ci --query "AccessKey.[AccessKeyId,SecretAccessKey]" --output text
$id, $secret = $k -split "\s+"
[IO.File]::WriteAllText("$dir\aws-access-key-id", $id, $utf8)
[IO.File]::WriteAllText("$dir\aws-secret-access-key", $secret, $utf8)
Remove-Variable k, secret
# Jenkins admin password: a random one, also shown once so you can log in
$pw = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
[IO.File]::WriteAllText("$dir\admin-password", $pw, $utf8)
# Git deploy key
Copy-Item "$HOME\.matinee\deploy-key-jenkins" "$dir\git-deploy-key"
```

The admin password is in `admin-password`; open it when you need to log in.

## Start, update, rebuild

From `infra\dev-vm` on the laptop:

| Situation | Command |
|---|---|
| New VM | `vagrant up` (runs all provisioners, Jenkins last) |
| Existing VM, first time or after changing a file here | `vagrant provision --provision-with docker,jenkins-files,jenkins-secrets,jenkins` |
| Check | `vagrant ssh -c "sudo docker compose --project-directory /opt/matinee/jenkins ps"` |
| Logs | `vagrant ssh -c "sudo docker compose --project-directory /opt/matinee/jenkins logs --tail 100"` |

Restarting the container (`docker compose restart`) keeps the configuration: JCasC applies `casc.yaml` again, so both jobs and their triggers come back. `install-jenkins.sh` starts both jobs once after every `vagrant provision`; after that `services` runs for each new commit on `main` (polled every 5 min) and `refresh-ecr-pull-secret` every 6 hours. Jobs queued from `casc.yaml` itself would be dropped, because Jenkins loads its saved queue after JCasC has run.

## Security notes

- The CI user can only log in to ECR and push/pull the matinee repositories (ADR-049).
- Jenkins uses the VM's Docker socket, which is root on the VM: accepted for DEV only (ADR-051).
- GitHub's SSH host key is pinned in `casc.yaml`.
