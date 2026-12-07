# ADR-014 PROD network: one public subnet, no NAT, admin via SSM

- **Problem:** No NAT gateway, load balancer or Elastic IP; customers must reach the app; nothing else should be public.
- **Options:** Private subnet + NAT instance; public subnet with tight security group.
- **Decision:** One public subnet; SG inbound 80/443 only; no SSH, no 6443; SSM Session Manager and port forwarding for admin; free S3 gateway endpoint; IMDSv2.
- **Why:** The instance needs internet egress and must serve customers; a NAT instance would add cost and a second server, which is not allowed.
- **Consequences:** Public IP changes on every start (published to SSM + SNS). Exposure is controlled by SG + NetworkPolicies.
