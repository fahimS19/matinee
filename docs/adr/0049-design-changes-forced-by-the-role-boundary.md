# ADR-049 Design changes forced by the role boundary — Accepted

- **Problem:** The BOUNDARY policy (ADR-048) caps every role we create. Three planned items need actions it does not list:
  - The boot script writes the public IP to SSM `/trainee-30246/matinee/public-ip`, which needs `ssm:PutParameter`.
  - The daily EBS snapshot by the scheduler role needs `ec2:CreateSnapshot`.
  - The prune Lambda needs `ec2:DescribeSnapshots` and `ec2:DeleteSnapshot`.

  ADR-015 also has Jenkins push to ECR with the engineer's own access key, which can do everything the engineer can.
- **Options:**
  - Public IP:
    - (a) SNS message only;
    - (b) also write it to an instance tag. Rejected: roles have no `ec2:CreateTags`.
  - Snapshots:
    - (a) keep only the logical dumps to S3 (ADR-023's first half);
    - (b) take snapshots by hand from the engineer's user;
    - (c) Data Lifecycle Manager. Rejected: no `dlm:*` permission and no allowed service role.
  - CI credentials:
    - (a) the engineer's key assumes `role-ci` (ADR-015);
    - (b) a CI user `trainee-30246-matinee-user-ci` with the boundary, an ECR-push-only policy and its own access key in the Jenkins credential store.
- **Decision** (accepted by the engineer on 10 Dec 2026):
  - Public IP (a): the boot script publishes the new IP to `trainee-30246-matinee-sns-alerts`. The engineer can also read it with `aws ec2 describe-instances`.
  - Backups (a): daily `pg_dump` + `mongodump` CronJobs to the backup bucket with its 14-day lifecycle. No EBS snapshot schedule, no `role-scheduler` snapshot permission, no `-sched-snapshot`, no `-lambda-snapshot-prune`, no `-role-snapshot-prune`. A manual snapshot before risky changes stays possible (b).
  - CI (b): the CI user replaces `role-ci`. The academy's ACCESS policy provides for exactly this (`ManageTeamCIUser`).
- **Why:**
  - Each of the three items is impossible under the boundary.
  - Logical dumps already restore onto a rebuilt instance (ADR-023), so recovery stays possible, only slower.
  - A CI key that can only push images limits the damage if the DEV VM leaks it.
- **Consequences:**
  - Changes ADR-023: no snapshots.
  - Changes the ADR-015 consequence: the CI user's key instead of the engineer's.
  - Recovery after losing the data volume = restore the latest dumps (RPO ≤ 1 day). Documented in `07-recovery.md` in W4.
  - ARCHITECTURE.md §3.2, §6, §10 and §12, the Technical Specification, the Project Plan, the WBS, the Redmine plan (#661152, #661186) and BUILD_PLAN were changed on 10 Dec 2026.
  - The CI user gets its own inline policy `-policy-ci` (ECR login + push/pull on `-ecr-*`) and the boundary. Its access key is made by hand with `aws iam create-access-key`, not by Terraform, so the secret never enters the Terraform state (ADR-051).
  - SSM SecureString read through a role: tested 9 Dec 2026 (#661150). From the PROD instance as `assumed-role/trainee-30246-matinee-role-ec2`, `ssm get-parameter --with-decryption` on `/trainee-30246/matinee/redis-password` returned the value. The boundary has no `kms:Decrypt`, but the AWS-managed `aws/ssm` key works, so External Secrets can use role-ec2.
