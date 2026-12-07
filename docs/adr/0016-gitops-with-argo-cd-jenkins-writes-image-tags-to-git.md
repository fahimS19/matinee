# ADR-016 GitOps with Argo CD; Jenkins writes image tags to Git

- **Problem:** Deploy to DEV and PROD without exposing the PROD Kubernetes API and with full traceability.
- **Options:** Jenkins `kubectl apply`/`helm upgrade` (push); Argo CD or Flux (pull).
- **Decision:** Argo CD in each cluster (trimmed install) syncs `deploy/` from Git with auto-sync, self-heal and prune. Jenkins promotes by committing the new image tag to the env overlay.
- **Why:** PROD never needs inbound admin access; every deployment is a Git commit; rollback = `git revert`; manual drift is reverted. Argo CD's UI helps operation and demos. Flux was lighter but has no built-in UI.
- **Consequences:** Jenkins needs push access to the repo (deploy key / bot token). Pipelines ignore deploy-only commits.
