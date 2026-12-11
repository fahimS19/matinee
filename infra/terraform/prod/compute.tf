# The PROD server and its two volumes (ARCHITECTURE.md §11, ADR-033).

locals {
  # Canonical's Ubuntu 24.04 LTS amd64 image ubuntu-noble-24.04-amd64-server-20261205.
  # Pinned: a "most recent" lookup would replace the server whenever Canonical
  # publishes a new image.
  ami_id = "ami-0f3cf53976cd62294"
}

# The data volume lives apart from the server: replacing or rebuilding the
# server keeps the databases (all PVCs live on it).
resource "aws_ebs_volume" "data" {
  availability_zone = local.zone
  type              = "gp3"
  size              = 10
  # Encrypted with the AWS-managed aws/ebs key (no key of our own to manage).
  encrypted = true

  tags = { Name = "${local.prefix}-ebs-data-01" }
}

resource "aws_instance" "app" {
  ami                    = local.ami_id
  instance_type          = "t3a.medium"
  subnet_id              = aws_subnet.public_a.id
  vpc_security_group_ids = [aws_security_group.app.id]
  iam_instance_profile   = aws_iam_instance_profile.ec2.name
  monitoring             = false # detailed monitoring costs extra

  # "unlimited" (ADR-054, replaces ADR-050's "standard"): in standard mode a new
  # server starts with no credits and is held at the 20 %-per-vCPU baseline;
  # the first boot then stalled (credit balance 0, 76 % steal, 11 Dec). CPU above
  # the baseline costs $0.05 per vCPU-hour; watched with the CloudWatch metric
  # CPUSurplusCreditsCharged.
  credit_specification {
    cpu_credits = "unlimited"
  }

  # IMDSv2 only. Hop limit 2 lets pods (one network hop further) reach the
  # instance role, which k3s and External Secrets use.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  root_block_device {
    volume_type           = "gp3" # written out: the academy policy refuses anything else
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }

  # The academy policy refuses RunInstances unless the root volume carries our
  # Owner tag in that same call. volume_tags is what the provider sends there
  # (root_block_device tags would be added only afterwards).
  volume_tags = merge(local.common_tags, { Name = "${local.prefix}-ebs-root-01" })

  # CRLF would break bash, so line ends are forced to LF whatever the checkout.
  user_data = replace(templatefile("${path.module}/user-data.sh.tftpl", {
    data_volume_serial = replace(aws_ebs_volume.data.id, "-", "")
    # gzip + base64: both scripts together would not fit in 16 KB as plain base64.
    install_k3s_gz_b64    = base64gzip(replace(file("${path.module}/../../bootstrap/install-k3s.sh"), "\r\n", "\n"))
    install_argocd_gz_b64 = base64gzip(replace(file("${path.module}/../../bootstrap/install-argocd.sh"), "\r\n", "\n"))
  }), "\r\n", "\n")

  tags = { Name = "${local.prefix}-ec2-app-01" }

  lifecycle {
    # user_data runs only on the first boot, so a later change (for example to
    # install-k3s.sh) would only stop and start the server for nothing.
    # To run a new version: terraform apply -replace=aws_instance.app
    # volume_tags: the provider would also push them onto the data volume,
    # which has its own Name, and the two would fight on every apply.
    ignore_changes = [user_data, volume_tags]
  }
}

resource "aws_volume_attachment" "data" {
  device_name = "/dev/sdf" # shown as NVMe inside; user-data finds it by volume ID
  volume_id   = aws_ebs_volume.data.id
  instance_id = aws_instance.app.id
  # Stop the server before detaching, so the file system is never cut off live.
  stop_instance_before_detaching = true
}
