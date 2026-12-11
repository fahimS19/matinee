# ADR-054 PROD server: CPU credits "unlimited" instead of "standard"

Replaces the credit choice of ADR-050 (the rest of ADR-050 stands).

- **Problem:**
  - `t3a.medium` is a burstable type: it may always use 20 % of each of its 2 vCPUs (the baseline) and earns 24 CPU credits an hour; a credit buys one vCPU at 100 % for one minute.
  - ADR-050 chose `standard` mode so the server could never cost more than its hourly price. In that mode a server without credits is held at the baseline.
  - On 11 Dec the first boot of the new server (#661155) finished user-data in ~15 min, but Argo CD then stalled: 5 of 14 Applications created, health probes timing out in every namespace (CoreDNS, Traefik, metrics-server, Argo CD), repo-server restarted. Measured: CloudWatch `CPUCreditBalance` ≈ 0 for the whole hour after launch, `top` showed **76 % steal** and a load average of ~7 on 2 vCPUs. A new instance in standard mode starts with no saved credits, and the first boot (k3s, Argo CD, three Helm charts, image pulls) spends each one as soon as it is earned.
- **Options:** (a) stay `standard` and wait for credits; (b) `unlimited`; (c) a larger instance type.
- **Decision:** (b) `credit_specification { cpu_credits = "unlimited" }` in `infra/terraform/prod/compute.tf`. Applied in place (`ModifyInstanceCreditSpecification`), no reboot.
- **Why:**
  - (a) is slow and may never settle: failed liveness probes restart pods, which costs more CPU. Every rebuild (#661156) and many daily starts would hit it again.
  - (c) is not allowed: the academy SERVICES policy permits only `t3a.medium`.
  - Allowed by the academy policies (read 11 Dec): ACCESS allows `ec2:*` in the region; ISOLATION denies `ec2:Modify*` only on resources without our `Owner` tag; SERVICES has no rule on credits.
  - Cost is small and bounded. Credits earned are spent first; only CPU above the baseline is billed, at $0.05 per vCPU-hour. A boot or start spike costs about $0.02–0.05. The absolute worst case for the ~80 running hours left (both vCPUs at 100 % the whole time) is 1.6 vCPU × 80 h × $0.05 ≈ $6.40. Expected project total stays ≈ $5–6, inside the engineer's $10–12 limit.
- **Consequences:**
  - Watched: CloudWatch `CPUSurplusCreditsCharged` for the instance at the end of each working day, and Cost Explorer twice a week (ARCHITECTURE.md §10). If steady-state CPU stays above the baseline (40 % of one vCPU in total), reduce load (Argo CD processors, scrape intervals) rather than pay for it.
  - The open item "t3a in unlimited mode costs extra" (BUILD_PLAN) is answered the other way: the risk is accepted and measured.

## Review, 11 Dec (Checkpoint 2 feedback)

The reviewer asked whether `standard` is enough again once the first boot is over. Measured on the rebuilt server (CloudWatch, 30-minute averages):

| Time (Dhaka) | CPUUtilization avg / max | CPUSurplusCreditBalance | CPUSurplusCreditsCharged |
| --- | --- | --- | --- |
| 17:00 (first boot) | 68.7 % / 96.6 % | 4.0 | 0 |
| 17:30 | 22.8 % / 26.9 % | 9.5 | 0 |
| 18:00 | 21.9 % / 25.6 % | 10.8 | 0 |

- The steady state is about 22 % of the instance, just above the 20 % baseline. In `standard` mode the server would be held at 20 % once its credits ran out, so probes would start failing again after some hours, and every boot would stall as on 11 Dec.
- In `unlimited` mode the small surplus is borrowed from the next earned credits. Only what is still borrowed when the server stops, or over the 24-hour limit, is charged: 11 credits ≈ $0.01.
- **Result:** keep `unlimited`. Check again after a full scheduled day (start 09:00, stop 19:00, ADR-056) with `CPUSurplusCreditsCharged`, and lower the steady CPU in Week 3 (Argo CD reconcile interval, data-generator rate) rather than go back to `standard`.
