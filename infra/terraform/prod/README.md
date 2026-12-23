# prod

The PROD stack: network (#661148), server, volumes and IAM roles (#661149), ECR repositories and SSM parameters (#661150). Design: [ARCHITECTURE.md §11](../../../docs/ARCHITECTURE.md). The rules that make it pass the academy IAM policies are in ADR-048.

| File | Creates |
|---|---|
| `versions.tf` | Terraform and provider pins; S3 backend: `s3://trainee-30246-matinee-s3-iac-state/prod/terraform.tfstate`, locked with a `.tflock` object (`use_lockfile`) |
| `main.tf` | provider (`us-east-1`, 4 tags in `default_tags`) and the shared values (name prefix, CIDRs, zone) |
| `network.tf` | VPC `-vpc-main` `10.19.0.0/16`; subnet `-subnet-public-a` `10.19.1.0/24` in `us-east-1a`, public IP on launch; internet gateway `-igw-main`; route table `-rt-public` (0.0.0.0/0 → IGW) and its association; S3 gateway endpoint `-vpce-s3`; security group `-sg-app` (in 80, 443; out all) |
| `iam.tf` | roles `-role-ec2` (+ instance profile `-profile-ec2`), `-role-export` (trusted by role-ec2 only), `-role-scheduler` (start/stop only), each with the academy boundary and an inline policy `-policy-<role>` |
| `compute.tf` | data volume `-ebs-data-01` (gp3 10 GB, encrypted), server `-ec2-app-01` (`t3a.medium`, pinned Ubuntu 24.04 AMI, IMDSv2 hop limit 2, credits `unlimited` (ADR-054), root `-ebs-root-01` gp3 20 GB encrypted) and the volume attachment (ADR-050) |
| `user-data.sh.tftpl` | first boot only: mount the data volume at `/mnt/data`, 2 GiB swap, the embedded `infra/bootstrap/install-k3s.sh` (`MATINEE_ENV=prod`), AWS CLI 2.43.6, the Argo CD deploy key from SSM, the embedded `install-argocd.sh` → Argo CD follows `deploy/argocd/prod` (ADR-053). Scripts embedded gzip + base64 (`base64gzip`), ~14.4 KB of the 16 KB limit |
| `ecr.tf` | one repository `-ecr-<component>` per component (8), tags immutable, scan on push asked for but overridden by the account's registry setting (ADR-075) |
| `ssm.tf` | 13 SecureString parameters `/trainee-30246/matinee/<name>` with the placeholder `change-me`; real values set with `aws ssm put-parameter --overwrite`, kept by `ignore_changes = [value]` (no secret in code or state) |
| `scheduler.tf` | group `-schedgroup-main` (tagged) and the schedules `-sched-start` 09:00 on the listed working days only (21–24 and 28–29 Dec 2026, no holiday, ADR-069) / `-sched-stop` 19:00 Mon–Fri, Asia/Dhaka, calling `ec2:StartInstances` / `StopInstances` as `role-scheduler` (ADR-056); times are the variables `start_cron` / `stop_cron` |
| `logs.tf` | CloudWatch log groups `/trainee-30246/matinee/<container>` (6 components + `fluent-bit` fallback), 7-day retention; Fluent Bit only writes to them (ADR-059) |
| `alerts.tf` | SNS topic `-sns-alerts` (Alertmanager and the CloudWatch watchdog) and an `email` subscription to `var.alert_email` (#661176, ADR-062) |
| `watchdog.tf` | CloudWatch alarms `-alarm-ec2-system` (`StatusCheckFailed_System` ≥ 1 for 2 min → `ec2:recover` + SNS) and `-alarm-ec2-instance` (`StatusCheckFailed_Instance` ≥ 1 for 3 min → `ec2:reboot` + SNS), OK → SNS, missing data = OK (#661178, ADR-064); each description links to its runbook entry (`docs/06-runbook.md` §7.13, §7.14) |
| `outputs.tf` | VPC, subnet, security group and instance IDs; role ARNs; ECR repository URLs; alerts topic ARN; watchdog alarm names |

The state bucket comes from [state-bootstrap](../state-bootstrap/README.md) and must exist first.

## Rules from the academy policies (ADR-048)

- **Tags in the create call.** `Owner = trainee-30246` must arrive in the create call itself; tagging afterwards is too late. `default_tags` does this. Never remove `Owner` from `default_tags`.
- **Untagged resources are off limits.** Every VPC comes with a main route table, a default security group and a default network ACL, all untagged. Changing them is refused, so this stack never manages them: no `aws_default_*` resources and no `aws_main_route_table_association`.
- **Inline security group rules only.** Don't switch to `aws_vpc_security_group_ingress_rule`.
- **Root volume tags go in `volume_tags`**, which the provider sends in RunInstances; `root_block_device.tags` would come too late. `volume_tags` is ignored after creation (ADR-050).
- **Every role has `permissions_boundary`** = the academy boundary, and asks only for actions the boundary lists.

## Rebuild the server

user-data runs only on the first boot, and Terraform ignores later changes to it. Before a first boot the SSM values must be set (`scripts/put-prod-secrets.sh`; the deploy key per ADR-051), and the code Argo CD should run must be on `main`. To roll out a new `install-k3s.sh` or AMI: `terraform apply -replace=aws_instance.app`.

Full rebuild (#661156 Checkpoint 2; #661187 drill 2), from PowerShell in this folder:

```powershell
terraform destroy -target="aws_vpc.main" -target="aws_ebs_volume.data" -target="aws_iam_role.ec2" -target="aws_iam_role.export" -target="aws_iam_role.scheduler"
terraform plan -out tfplan; terraform apply tfplan
```

- Destroyed and made again (21 resources): the network (VPC, subnet, internet gateway, route table and its association, S3 endpoint, security group), the server, both volumes and the attachment, the three roles with their policies and the instance profile, the start/stop schedules and the two watchdog alarms. Terraform adds everything that depends on a target, so five targets are enough.
- Kept, on purpose:
  - the ECR repositories, which hold the images built by Jenkins (pushing them again is a CI job, not part of the platform);
  - the 13 SSM parameters, whose values are set by hand and never in code (`scripts/put-prod-secrets.sh`);
  - the CI user, whose access key lives on the DEV VM;
  - the state and data buckets, which are in `state-bootstrap` with `prevent_destroy`.
- The data volume is new, so the databases start empty and the catalog is seeded again. Watch the boot with `sudo tail -f /var/log/cloud-init-output.log` in a Session Manager shell.
- Bring the data back from the newest S3 backup (ADR-072) as soon as Application `backup` is Synced and `postgres-0` and `mongo-0` are Running: `sudo k3s kubectl -n data create job --from=cronjob/restore restore-1`. Take a backup first if the old server still runs: `sudo k3s kubectl -n data create job --from=cronjob/backup backup-pre-rebuild`.
- Measured 11 Dec: 17 destroyed, 17 added, 12 min 07 s from `destroy` to 14 healthy applications. (Server and data volume only, earlier that day: 26 min 31 s.)
- Measured 22 Dec (#661187 drill 2, with the data): 21 destroyed, 21 added; `destroy` 08:14 UTC, apply done 08:19, restore Job 08:26:40–08:27:32 (52 s, 115 users, 514 bookings, 514 payments, 218 catalog documents), all 19 applications Healthy by 08:29:21: about 15 min, 0 rows lost against the backup taken at 08:04:53.

## Run

Credentials: the engineer's AWS CLI profile. Variables: copy `terraform.tfvars.example` to `terraform.tfvars` (Git ignores it) and set `alert_email`; after the first apply, click the link in the "AWS Notification - Subscription Confirmation" email.

```sh
terraform init
terraform fmt -check
terraform validate
terraform plan -out tfplan
terraform apply tfplan
terraform plan          # must show "No changes"
```

## Check

```sh
aws ec2 describe-vpcs --filters Name=tag:Name,Values=trainee-30246-matinee-vpc-main
aws ec2 describe-security-groups --filters Name=group-name,Values=trainee-30246-matinee-sg-app --query "SecurityGroups[].IpPermissions[].[FromPort,ToPort,IpRanges[].CidrIp]"
aws ec2 describe-route-tables --filters Name=tag:Name,Values=trainee-30246-matinee-rt-public --query "RouteTables[].Routes[].[DestinationCidrBlock,DestinationPrefixListId,GatewayId]"
aws s3 ls s3://trainee-30246-matinee-s3-iac-state/prod/
```

Server (the instance ID is in `terraform output instance_id`):

```sh
aws ssm start-session --target <instance-id>
sudo cloud-init status --wait          # "status: done"
sudo tail -n 20 /var/log/cloud-init-output.log
sudo k3s kubectl get nodes -o wide     # Ready
df -h /mnt/data && swapon --show
```
