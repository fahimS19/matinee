# Jenkins (DEV VM)

Jenkins checks every change and pushes the images to ECR (ADR-015, #661152, #661168). It runs in Docker Compose on the DEV VM, outside k3s, at http://192.168.56.10:8081 (user `admin`). Everything it knows comes from this folder at every start (Configuration as Code); nothing is set up in its UI.

| File | What it does |
|---|---|
| `Dockerfile` | Official Jenkins LTS (pinned by digest) + Docker CLI/buildx, AWS CLI, kubectl (all pinned) + the plugins |
| `plugins.txt` | Plugin versions |
| `casc.yaml` | Admin user, credentials (read from secret files), GitHub host key, the two jobs (`matinee`, `refresh-ecr-pull-secret`) |
| `docker-compose.yml` | Port 8081, `jenkins_home` volume, Docker socket, secret files |
| `install-jenkins.sh` | Run by Vagrant: copies the files and secrets to `/opt/matinee/`, makes the kubeconfig, `docker compose up -d --build` |
| `kubernetes/ecr-pull-access.yaml` | ServiceAccount that may only renew Secret `ecr-pull` in namespace `matinee` |
| `../pipelines/services.Jenkinsfile` | Multibranch job `matinee`: gitleaks, then lint, unit tests, Semgrep, build, Trivy for each changed component; push to ECR on `main` only (ADR-057) |
| `../pipelines/ecr-pull-secret.Jenkinsfile` | Job `refresh-ecr-pull-secret`: every 6 h, renew `ecr-pull` (ECR tokens last 12 h) |

## Pipeline (job `matinee`, ADR-057)

One multibranch job builds every branch of the repository with `ci/pipelines/services.Jenkinsfile`. It scans GitHub every 5 minutes (GitHub cannot reach the laptop, so no webhooks).

| Step | Runs | Fails the build when |
|---|---|---|
| Find changed components | branch: folders that differ from `main`; `main`: components whose tag is not in ECR | — |
| gitleaks v8.30.1 | once, over the new commits (branch: `origin/main..HEAD`; `main`: since the last successful build); settings in `/.gitleaks.toml` | any secret is found |
| Lint + unit tests | per component, in its Dockerfile's base image: Go `gofmt -l`, `go vet`, `go test`; Node `npm ci`, `npm run lint`, `npm test`; Python `ruff check`, `ruff format --check`, `pytest` | a linter or test fails |
| Semgrep 1.189.0 | per component, rule set `p/default` | a rule marked ERROR matches |
| docker build | per component, image `matinee-ci/<name>:<tag>` on the VM | the build fails |
| Trivy 0.77.0 | per component, on the saved image | never: report only, lists fixable HIGH/CRITICAL findings (ADR-057) |
| Push to ECR | `main` only | — |

Each tool runs in a throw-away container that sees only this build's workspace (`/work`) and the tool cache `ci-cache` (`/cache`), both folders of the volume `matinee-ci_jenkins_home`, never the rest of Jenkins home.

Branch → job name: `feature/RM-1-x` appears as `feature%2FRM-1-x` under job `matinee`. A pull request is checked through its branch.

The old job `build-all-images` (before #661168) is not deleted by `casc.yaml`: delete it once in the UI (job → Delete Pipeline).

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

Restarting the container (`docker compose restart`) keeps the configuration: JCasC applies `casc.yaml` again, so both jobs and their triggers come back. `install-jenkins.sh` starts both jobs once after every `vagrant provision`; after that `matinee` scans the branches every 5 min and builds each branch with a new commit and `refresh-ecr-pull-secret` every 6 hours. Jobs queued from `casc.yaml` itself would be dropped, because Jenkins loads its saved queue after JCasC has run.

## Security notes

- The CI user can only log in to ECR and push/pull the matinee repositories (ADR-049).
- Jenkins uses the VM's Docker socket, which is root on the VM: accepted for DEV only (ADR-051).
- GitHub's SSH host key is pinned in `casc.yaml`.
