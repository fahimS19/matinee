# ADR-028 Monorepo, trunk-based branching, Conventional Commits

- **Problem:** Handbook requires one private repository and traceability to Redmine.
- **Options:** Repo per service (not allowed); monorepo with GitFlow; monorepo trunk-based.
- **Decision:** Monorepo; short-lived branches `<type>/<ticket>-<desc>` merged to `main` via PR; commits `<type>(<scope>): <summary> refs #<ticket>`; no force push or history rewrite; release tags `vX.Y.Z`.
- **Why:** Simple for one engineer; every change traceable to a ticket; matches the per-service CI filter.
- **Consequences:** Path-based change detection in Jenkins.
- **Amended by ADR-039:** branch names are `<type>/RM-<ticket>-<desc>`.
- **Amended by ADR-045:** commit messages are `refs #<ticket> <summary>`; the rest of this record stands.
