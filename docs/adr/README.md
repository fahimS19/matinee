# Matinee — Decision Records

Format (handbook §5.1): problem, options, decision, why, consequences. Status: `Accepted`, `Proposed` (needs a check or approval), `Superseded by ADR-nnn`. One file per record (`NNNN-<title>.md`); add a new record as the next number and a row in this index; never delete one — supersede it.

| ADR | Title | Status |
|---|---|---|
| 001 | [Write own application code](0001-write-own-application-code.md) | Accepted |
| 002 | [Languages: Go, Node.js (TypeScript), Python](0002-languages-go-node-js-typescript-python.md) | Accepted |
| 003 | [REST/JSON between services, not gRPC](0003-rest-json-between-services-not-grpc.md) | Accepted |
| 004 | [RabbitMQ for background work](0004-rabbitmq-for-background-work.md) | Accepted |
| 005 | [One PostgreSQL server, one database and login per service](0005-one-postgresql-server-one-database-and-login-per-service.md) | Accepted |
| 006 | [MongoDB for the catalog](0006-mongodb-for-the-catalog.md) | Accepted |
| 007 | [Redis for seat holds](0007-redis-for-seat-holds.md) | Accepted |
| 008 | [RS256 JWT verified locally by each service](0008-rs256-jwt-verified-locally-by-each-service.md) | Accepted |
| 009 | [Mock payment with idempotency key](0009-mock-payment-with-idempotency-key.md) | Accepted |
| 010 | [DEV on a Vagrant + VirtualBox VM, not WSL](0010-dev-on-a-vagrant-virtualbox-vm-not-wsl.md) | Accepted (RAM changed to 7 GiB by ADR-046) |
| 011 | [PROD on k3s on a single EC2 instance](0011-prod-on-k3s-on-a-single-ec2-instance.md) | Accepted |
| 012 | [One bootstrap script for DEV and PROD](0012-one-bootstrap-script-for-dev-and-prod.md) | Accepted |
| 013 | [Data stores as own StatefulSets with official images](0013-data-stores-as-own-statefulsets-with-official-images.md) | Accepted |
| 014 | [PROD network: one public subnet, no NAT, admin via SSM](0014-prod-network-one-public-subnet-no-nat-admin-via-ssm.md) | Accepted |
| 015 | [Jenkins for CI, inside the DEV VM](0015-jenkins-for-ci-inside-the-dev-vm.md) | Accepted (credentials changed by ADR-049) |
| 016 | [GitOps with Argo CD; Jenkins writes image tags to Git](0016-gitops-with-argo-cd-jenkins-writes-image-tags-to-git.md) | Accepted |
| 017 | [Argo Rollouts canary with automatic rollback](0017-argo-rollouts-canary-with-automatic-rollback.md) | Accepted |
| 018 | [Kustomize for own apps, Helm for third-party components](0018-kustomize-for-own-apps-helm-for-third-party-components.md) | Accepted |
| 019 | [One registry (ECR), immutable tags, promote the same image](0019-one-registry-ecr-immutable-tags-promote-the-same-image.md) | Accepted |
| 020 | [Secrets: SSM + External Secrets (PROD), Sealed Secrets (DEV)](0020-secrets-ssm-external-secrets-prod-sealed-secrets-dev.md) | Accepted |
| 021 | [Observability: Prometheus stack + Fluent Bit → CloudWatch](0021-observability-prometheus-stack-fluent-bit-cloudwatch.md) | Accepted |
| 022 | [Alerts by SNS email; CloudWatch watchdog for the server](0022-alerts-by-sns-email-cloudwatch-watchdog-for-the-server.md) | Accepted |
| 023 | [Backups: logical dumps to S3 + EBS snapshots](0023-backups-logical-dumps-to-s3-ebs-snapshots.md) | Accepted (snapshots dropped by ADR-049) |
| 024 | [Scheduled start/stop with EventBridge Scheduler](0024-scheduled-start-stop-with-eventbridge-scheduler.md) | Accepted |
| 025 | [Data flow: export job → S3 raw → Databricks (push)](0025-data-flow-export-job-s3-raw-databricks-push.md) | Accepted |
| 026 | [Data generator drives the public API](0026-data-generator-drives-the-public-api.md) | Accepted |
| 027 | [TLS with a self-signed certificate on the Gateway](0027-tls-with-a-self-signed-certificate-on-the-gateway.md) | Accepted |
| 028 | [Monorepo, trunk-based branching, Conventional Commits](0028-monorepo-trunk-based-branching-conventional-commits.md) | Accepted |
| 029 | [Terraform with S3 remote state and native locking](0029-terraform-with-s3-remote-state-and-native-locking.md) | Accepted |
| 030 | [Admin UIs private, reached by SSM port forwarding](0030-admin-uis-private-reached-by-ssm-port-forwarding.md) | Accepted |
| 031 | [Per-workload AWS access on k3s](0031-per-workload-aws-access-on-k3s-proposed.md) | Proposed |
| 032 | [AWS region: us-east-1](0032-aws-region-us-east-1.md) | Accepted |
| 033 | [Two EBS volumes (root 20 GB + data 10 GB)](0033-two-ebs-volumes-root-20-gb-data-10-gb.md) | Accepted |
| 034 | [Gateway: Traefik controller with the Kubernetes Gateway API](0034-gateway-traefik-controller-with-the-kubernetes-gateway-api.md) | Accepted |
| 035 | [Database schema created by the service at startup (embedded, idempotent SQL)](0035-database-schema-created-by-the-service-at-startup-embedded-i.md) | Accepted |
| 036 | [Catalog seed inside catalog-svc, stable ids and upserts](0036-catalog-seed-inside-catalog-svc-stable-ids-and-upserts.md) | Accepted |
| 037 | [catalog-svc has no authentication](0037-catalog-svc-has-no-authentication.md) | Accepted |
| 038 | [Transactional outbox for `booking.confirmed`](0038-transactional-outbox-for-booking-confirmed.md) | Accepted (relay locking changed by ADR-073) |
| 039 | [Branch names `<type>/RM-<ticket>-<desc>`; LF line endings for Go and shell files](0039-branch-names-type-rm-ticket-desc-lf-line-endings-for-go-and.md) | Accepted |
| 040 | [notification-svc: quorum queue with delivery limit, reject-based retry, in-memory dedupe](0040-notification-svc-quorum-queue-with-delivery-limit-reject-bas.md) | Accepted |
| 041 | [Frontend keeps the login token in `sessionStorage`](0041-frontend-keeps-the-login-token-in-sessionstorage.md) | Accepted |
| 042 | [Python transitive dependencies locked with `constraints.txt`](0042-python-transitive-dependencies-locked-with-constraints-txt.md) | Accepted |
| 043 | [Container images and the local compose stack](0043-container-images-and-the-local-compose-stack.md) | Accepted |
| 044 | [Grafana on the engineer's laptop; Prometheus and Alertmanager stay in each cluster](0044-grafana-on-the-engineer-s-laptop-prometheus-and-alertmanager.md) | Accepted |
| 045 | [Commit messages start with the Redmine reference: `refs #<ticket> <summary>`](0045-commit-messages-start-with-the-redmine-reference-refs-ticket.md) | Accepted |
| 046 | [DEV VM memory 7 GiB instead of 10 GiB](0046-dev-vm-memory-7-gib-instead-of-10-gib.md) | Accepted |
| 047 | [Data store manifests: a Kustomize folder per store, cheap probes, no fsGroup](0047-data-store-manifests-kustomize-folder-per-store-cheap-probes.md) | Accepted |
| 048 | [Terraform follows the academy IAM policies](0048-terraform-follows-the-academy-iam-policies.md) | Accepted |
| 049 | [Design changes forced by the role boundary](0049-design-changes-forced-by-the-role-boundary.md) | Accepted |
| 050 | [PROD server: pinned AMI, first-boot user-data, encrypted volumes](0050-prod-server-pinned-ami-first-boot-user-data-encrypted-volumes.md) | Accepted (credit mode replaced by ADR-054) |
| 051 | [Credentials for Jenkins and Argo CD](0051-credentials-for-jenkins-and-argo-cd.md) | Accepted |
| 052 | [Sealed Secrets: the project's own chart and image, with a DEV key kept on the laptop](0052-sealed-secrets-with-a-dev-key-kept-on-the-laptop.md) | Accepted |
| 053 | [PROD GitOps from the first boot: External Secrets on the instance role, ECR credential provider, HTTPS inside the cluster](0053-prod-gitops-from-first-boot-external-secrets-ecr-credential-provider.md) | Accepted |
| 054 | [PROD server: CPU credits "unlimited" instead of "standard"](0054-prod-cpu-credits-unlimited.md) | Accepted (replaces the credit choice of ADR-050) |
| 055 | [Skip k3s's own Gateway API CRD chart; install-k3s.sh keeps installing the CRDs](0055-skip-the-k3s-gateway-api-crd-chart.md) | Accepted |
| 056 | [Scheduled start and stop of the PROD server with EventBridge Scheduler](0056-scheduled-start-stop-with-eventbridge-scheduler.md) | Accepted |
| 057 | [One Jenkins job on main for all components, every check in a pinned container](0057-one-main-only-jenkins-job-and-checks-in-pinned-containers.md) | Accepted |
| 058 | [Promotion: Jenkins commits the tags straight to main, waits on Argo CD, one approval](0058-promotion-by-jenkins-commits-to-main.md) | Accepted (re-run of a stopped promotion: ADR-067; DEV wait changed by ADR-074) |
| 059 | [PROD logs: Fluent Bit chart to CloudWatch Logs, groups made by Terraform](0059-fluent-bit-to-cloudwatch-logs-in-prod.md) | Proposed |
| 060 | [Monitoring: the plain "prometheus" chart in both clusters instead of kube-prometheus-stack](0060-plain-prometheus-chart-in-both-clusters.md) | Proposed (replaces the stack choice of ADR-021) |
| 061 | [Canary: HTTPRoute weights by the Gateway API plugin, Prometheus checks per step](0061-canary-traffic-by-gateway-api-plugin-and-prometheus-analysis.md) | Proposed (implements ADR-017; error tolerance added by ADR-074) |
| 062 | [Alerts: rules in the chart's rule file, SNS receiver with the instance role, Mailpit in DEV](0062-alert-rules-as-chart-files-sns-receiver-by-instance-role.md) | Proposed (implements ADR-022) |
| 063 | [SLOs: Sloth-generated rules in a values file, 7-day windows, 7-day retention](0063-slo-rules-generated-by-sloth-into-a-values-file.md) | Proposed (implements ADR-060 for SLOs) |
| 064 | [Watchdog: two CloudWatch status-check alarms, recover and reboot, email by SNS](0064-cloudwatch-watchdog-recover-and-reboot-alarms.md) | Proposed (implements ADR-022 for the server) |
| 065 | [Data export: no MinIO in DEV, runs at 18:00, raw files written only if new](0065-data-export-in-dev-without-minio-export-at-18-00.md) | Proposed (changes the DEV line and the time of ADR-025) |
| 066 | [Trivy fails the build on fixable HIGH/CRITICAL; every image takes its security updates at build time](0066-trivy-fails-the-build-security-updates-in-every-image.md) | Accepted (changes the Trivy line of ADR-057) |
| 067 | [A re-run promotes images that are in ECR but not in PROD, no tag by hand](0067-re-run-promotes-images-already-in-ecr.md) | Accepted (changes one consequence of ADR-058) |
| 068 | [Server-side apply for the app Applications](0068-server-side-apply-for-the-app-applications.md) | Accepted (fixes the revert finding of #661171) |
| 069 | [The start schedule lists the remaining working days, so holidays are skipped](0069-start-schedule-lists-the-working-days.md) | Accepted (changes the start rule of ADR-056) |
| 070 | [The backup bucket lives in state-bootstrap; one backup pod dumps both databases and uploads with the AWS CLI](0070-backup-bucket-in-state-bootstrap-one-pod-three-steps.md) | Accepted (completes ADR-023 / ADR-049) |
| 071 | [NetworkPolicies per component next to the namespaces; Pod Security "restricted" enforced](0071-network-policies-per-component-and-pss-restricted-enforced.md) | Proposed |
| 072 | [A restore is a Job made from a suspended CronJob `restore`, labelled as the backup](0072-restore-is-a-suspended-cronjob-labelled-backup.md) | Proposed (changes the restore command of ADR-070) |
| 073 | [The outbox relay locks its batch with `FOR UPDATE SKIP LOCKED`](0073-outbox-relay-locks-its-batch-with-skip-locked.md) | Accepted (changes the two-replica point of ADR-038) |
| 074 | [The DEV gate stops with the reason, and the canary check rides out a Prometheus outage](0074-dev-gate-fails-fast-and-canary-tolerates-prometheus-errors.md) | Accepted (changes the DEV wait of ADR-058 and the analysis of ADR-061) |
| 075 | [Security review: third-party namespaces stay open; Trivy, not ECR, is the image scan](0075-security-review-third-party-namespaces-open-trivy-is-the-image-scan.md) | Accepted (changes the scan-on-push part of ADR-019 and ADR-066, completes ADR-071) |
