# ADR-052 Sealed Secrets: the project's own chart and image, with a DEV key kept on the laptop

- **Problem:**
  - ADR-020 chose Sealed Secrets for DEV, but the project rules say "no Bitnami charts or images". The Sealed Secrets controller image is published as `docker.io/bitnami/sealed-secrets-controller`, and the project (Apache-2.0) moved from `github.com/bitnami-labs` to `github.com/bitnami/sealed-secrets`.
  - The controller normally makes its own key pair when it first starts. `vagrant destroy` deletes that key, and the sealed files in Git can then no longer be opened: DEV would not rebuild from code (must-have 2).
- **Options:**
  - Tool: (a) Sealed Secrets from its own project; (b) SOPS + age with a decrypt step in the bootstrap; (c) plain Secrets made by hand (today's state, #661146).
  - Key: (a) let the controller make one and back it up after the first install; (b) make the key pair once on the laptop and load it before the controller starts.
- **Decision:**
  - Tool (a), recorded as a reasoned exception. The "no Bitnami" rule is about the Bitnami application catalogue (`bitnami/charts`, `bitnami/<app>` images), whose free images were moved behind a subscription in 2025. Sealed Secrets is a separate open-source project with its own releases. Checked on 10 Dec 2026: release v0.41.2 (26 Oct 2026), chart 2.22.0 from `https://bitnami.github.io/sealed-secrets`, image `0.41.2` pullable without a login. The image is pinned by digest (`sha256:e63ec6ec…`), so it cannot change under us.
  - Key (b): `openssl` makes an RSA-4096 key pair once in `%USERPROFILE%\.matinee\sealed-secrets\` (`tls.crt`, `tls.key`). `infra/bootstrap/install-argocd.sh` stores it in `kube-system` with the label `sealedsecrets.bitnami.com/sealed-secrets-key=active` before Argo CD installs the controller, and `keyrenewperiod: "0"` stops the controller from adding keys of its own.
  - The key was made on 10 Dec 2026 in Git Bash (Windows paths, because Git Bash's openssl is a Windows program and `MSYS_NO_PATHCONV=1`, needed for `-subj`, also stops the path conversion):
    `D=$(cygpath -m ~/.matinee/sealed-secrets); mkdir -p "$D"; MSYS_NO_PATHCONV=1 openssl req -x509 -days 3650 -nodes -newkey rsa:4096 -keyout "$D/tls.key" -out "$D/tls.crt" -subj "/CN=sealed-secret/O=sealed-secret"`. Valid until Dec 2036. Losing it means re-running the seal script with a new key, not losing data: the plain values stay in `.env`.
  - `scripts/seal-dev-secrets.sh` seals the git-ignored `.env` and `keys/` with the public certificate (no cluster needed) into `deploy/platform/secrets/dev/`.
- **Why:**
  - Sealed Secrets is what ADR-020 decided and what Argo CD handles natively (health of `SealedSecret` built in). SOPS would add a decryption plugin or a manual step.
  - A key that lives outside the VM makes `vagrant destroy/up` a pure rebuild: the same Git files open in the new cluster.
- **Consequences:**
  - Who has `tls.key` can read every DEV secret in Git: it is kept like the deploy keys (ADR-051), outside the repo. DEV passwords are local-only values anyway; PROD secrets never go through Sealed Secrets (SSM + External Secrets, ADR-020).
  - If the image ever stops being freely pullable, the fallback is (b) SOPS + age, as a new ADR.
  - Changing a DEV password: edit `.env`, run `scripts/seal-dev-secrets.sh`, commit; for an existing database also change the login by hand (the init scripts run only on an empty volume).
