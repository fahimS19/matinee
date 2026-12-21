# ADR-068 Server-side apply for the app Applications

- **Problem:**
  - #661171 (17 Dec): the revert of the bad booking-svc release (PR #59) removed a field (an extra `env` entry) and never reached PROD. Argo CD diffs server-side (`controller.diff.server.side: true`, install-argocd.sh), while the app Applications applied client-side; in that mix a field removed from Git is not seen as a difference, the Application stayed `Synced` and auto-sync skipped it. The field was removed by hand with `kubectl patch`. The Checkpoint 3 review (3.3) asks that the revert needs no manual step.
  - The platform Applications with large CRDs already use `ServerSideApply=true`; the eight app Applications did not.
- **Options:**
  - (a) Keep client-side apply and check every revert by hand.
  - (b) Turn off the server-side diff.
  - (c) `ServerSideApply=true` on the eight app Applications in DEV and PROD.
- **Decision:** (c), in `deploy/argocd/dev/apps.yaml` and `deploy/argocd/prod/apps.yaml`. The four routed Applications keep `RespectIgnoreDifferences=true` next to it.
- **Why:**
  - With server-side apply Argo CD owns the fields it applies (field manager), so a field removed from Git is removed from the object by the API server. Argo CD v3.6.4 moves the fields that `kubectl-client-side-apply` owned to its own manager on the first server-side sync, so the existing objects need no clean-up.
  - Apply and diff then work the same way, which is what the platform Applications already do.
  - (b) would make every Rollout look out of sync (defaults the API server adds), and (a) is the manual step the review asks to remove.
- **Consequences:**
  - The pod templates do not change, so the switch itself starts no new pods.
  - The Rollouts controller keeps its own fields: the Service selectors (`managedFieldsManagers`) and the HTTPRoute weights (`jqPathExpressions`) stay ignored, and `RespectIgnoreDifferences` puts their live values into what Argo CD applies.
  - Proof: a small bad release and its `git revert` in PROD, applied by Argo CD with no manual step (#661171).
  - Proven 21 Dec: bad release PR #76 aborted by the analysis at 20 % (AnalysisRun Failed, 94 × 503 in 87 s); its `git revert` (PR #77, `fe09fab`) was applied by Argo CD alone: the live Rollout lost `CATALOG_URL`, booking-svc Synced + Healthy, no `kubectl patch`.
