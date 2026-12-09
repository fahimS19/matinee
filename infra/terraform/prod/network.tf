# One VPC with one public subnet (no NAT gateway allowed; ARCHITECTURE.md §11).
#
# AWS creates a main route table, a default security group and a default
# network ACL with every VPC. They carry no Owner tag, and the academy policy
# refuses to change EC2 resources without our Owner tag. So we never touch them:
# the subnet gets its own route table, the server its own security group
# (ADR-048).

resource "aws_vpc" "main" {
  cidr_block           = local.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = "${local.prefix}-vpc-main" }
}

resource "aws_subnet" "public_a" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = local.public_subnet
  availability_zone = local.zone
  # The server gets a public IP at every start (no Elastic IP allowed).
  map_public_ip_on_launch = true

  tags = { Name = "${local.prefix}-subnet-public-a" }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = { Name = "${local.prefix}-igw-main" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = { Name = "${local.prefix}-rt-public" }
}

resource "aws_route_table_association" "public_a" {
  subnet_id      = aws_subnet.public_a.id
  route_table_id = aws_route_table.public.id
}

# Free gateway endpoint: S3 traffic (backups, data-raw, and ECR image layers,
# which ECR serves from S3) stays inside AWS. AWS adds the S3 route to the
# route table itself. The default endpoint policy (allow all) is kept on
# purpose: a policy limited to our buckets would block the ECR layer bucket.
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.${local.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.public.id]

  tags = { Name = "${local.prefix}-vpce-s3" }
}

# Inbound 80 and 443 only: no 22 (Session Manager instead of SSH), no 6443
# (kubectl through SSM port forwarding). Outbound all.
#
# Rules are inline blocks on purpose. The separate aws_vpc_security_group_*_rule
# resources would tag each rule (default_tags), which makes each rule an EC2
# resource of its own in the permission check. The academy's deny on
# ec2:Authorize* for resources without our Owner tag may then refuse it.
# Inline rules are not tagged, so only the (tagged) group is checked.
resource "aws_security_group" "app" {
  name        = "${local.prefix}-sg-app"
  description = "Matinee app server: HTTP and HTTPS in, all out"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTP (redirects to HTTPS)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "All outbound (ECR, SSM, S3, Databricks, OS updates)"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "${local.prefix}-sg-app" }
}
