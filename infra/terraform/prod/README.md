# prod

The PROD stack. It holds the network today. Server, IAM, ECR and SSM follow in #661149 and #661150. Design: [ARCHITECTURE.md §11](../../../docs/ARCHITECTURE.md). The rules that make it pass the academy IAM policies are in ADR-048.

| File | Creates |
|---|---|
| `versions.tf` | Terraform and provider pins; S3 backend: `s3://trainee-30246-matinee-s3-iac-state/prod/terraform.tfstate`, locked with a `.tflock` object (`use_lockfile`) |
| `main.tf` | provider (`us-east-1`, 4 tags in `default_tags`) and the shared values (name prefix, CIDRs, zone) |
| `network.tf` | VPC `-vpc-main` `10.19.0.0/16`; subnet `-subnet-public-a` `10.19.1.0/24` in `us-east-1a`, public IP on launch; internet gateway `-igw-main`; route table `-rt-public` (0.0.0.0/0 → IGW) and its association; S3 gateway endpoint `-vpce-s3`; security group `-sg-app` (in 80, 443; out all) |
| `outputs.tf` | VPC, subnet and security group IDs |

The state bucket comes from [state-bootstrap](../state-bootstrap/README.md) and must exist first.

## Rules from the academy policies (ADR-048)

- **Tags in the create call.** `Owner = trainee-30246` must arrive in the create call itself; tagging afterwards is too late. `default_tags` does this. Never remove `Owner` from `default_tags`.
- **Untagged resources are off limits.** Every VPC comes with a main route table, a default security group and a default network ACL, all untagged. Changing them is refused, so this stack never manages them: no `aws_default_*` resources and no `aws_main_route_table_association`.
- **Inline security group rules only.** Don't switch to `aws_vpc_security_group_ingress_rule`.

## Run

Credentials: the engineer's AWS CLI profile.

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
