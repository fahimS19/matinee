# ADR-023 Backups: logical dumps to S3 + EBS snapshots

- **Problem:** Prove restore; state RPO/RTO; no managed database backups available.
- **Options:** Velero; logical dumps; volume snapshots.
- **Decision:** Daily `pg_dump` + `mongodump` to the backup bucket (14-day lifecycle) before shutdown, plus daily EBS snapshot of the data volume (keep 7, pruned by Lambda).
- **Why:** Logical dumps restore anywhere (including a rebuilt instance); snapshots give a fast whole-volume restore. Velero adds memory and complexity.
- **Consequences:** RPO up to 24 h; documented in the recovery plan.
- **Changed by ADR-049 (10 Dec 2026):** no EBS snapshots and no prune Lambda, because the academy boundary has no `ec2:CreateSnapshot` / `DeleteSnapshot`. Backups are the daily dumps only; recovery after losing the data volume = restore the latest dumps. A manual snapshot from the engineer's user before a risky change stays possible.
