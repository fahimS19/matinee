# Matinee — Work Breakdown Structure (WBS)

Version 1.1, Mon 7 Dec 2026 (v1.0: Checkpoint 1, Fri 4 Dec). The WBS lists **what** is delivered: every deliverable broken into tasks of a day or less, with an estimate per task. It uses the same tree as Redmine: level 1 = Epic (one per week), level 2 = Story, level 3 = Task. **When** each task happens is in the [Project Plan](03-project-plan.md) and the [Redmine plan](redmine-plan.md) (same numbering, plus dates and descriptions).

v1.1 changes: re-planned to the final freeze on Thu 24 Dec, 17:00 (19 working days). The release work moves from W5 into W4 (1.4 → 4.5). W5 is the presentation day only. The SNS topic, start/stop schedule and backup bucket move out of 2.2.3. New 1.3.5 (7 Dec) moves the documents to the guideline file names. Estimates are now given per task.

```mermaid
flowchart LR
    root["Matinee production platform"]
    root --> w1["1 W1 Plan and run locally"]
    root --> w2["2 W2 Platform live"]
    root --> w3["3 W3 Safe changes, visible health"]
    root --> w4["4 W4 Handover ready, release frozen"]
    root --> w5["5 W5 Present and hand over"]
    w1 --> s11["1.1 Application"]
    w1 --> s12["1.2 Run and test locally"]
    w1 --> s13["1.3 Plan approved"]
    w1 --> s14["1.4 AWS and Databricks access"]
    w2 --> s21["2.1 DEV cluster"]
    w2 --> s22["2.2 PROD infrastructure"]
    w2 --> s23["2.3 Kubernetes and Argo CD"]
    w3 --> s31["3.1 Safe release to PROD"]
    w3 --> s32["3.2 Health visible"]
    w3 --> s33["3.3 Alerts and SLO"]
    w3 --> s34["3.4 Daily data flow"]
    w4 --> s41["4.1 Backup and recovery"]
    w4 --> s42["4.2 Security"]
    w4 --> s43["4.3 Trusted report"]
    w4 --> s44["4.4 Cost and documents"]
    w4 --> s45["4.5 Final release"]
    w5 --> s51["5.1 Handover and clean-up"]
```

Estimates are in hours and are set on Tasks only; every working day is planned at 8 h of task estimates (day-by-day list in the [Redmine plan](redmine-plan.md#daily-load)); a Story or Epic figure here is the sum of its Tasks, as Redmine calculates it. W1 estimates are the ones in Redmine (read on 7 Dec). MH = must-have number from the BRD.

## 1 W1 Plan the engagement and run the application locally

| WBS | Story / Task | MH | Est. | Redmine |
|---|---|---|---|---|
| **1.1** | **Build the application** | — | 4.09 | #659272 |
| 1.1.1 | Create all service skeletons | — | 0.7 | #659273 |
| 1.1.2 | Implement the user service | — | 0.5 | #659305 |
| 1.1.3 | Implement the catalog service | — | 0.05 | #659313 |
| 1.1.4 | Implement the payment service | — | 0.5 | #659326 |
| 1.1.5 | Implement the booking service | — | 0.67 | #659341 |
| 1.1.6 | Implement the notification service | — | 0.5 | #659415 |
| 1.1.7 | Implement the frontend service | — | 0.67 | #659441 |
| 1.1.8 | Implement the data generator | 8 | 0.5 | #659553 |
| **1.2** | **Run and test the application** | 3 | 0.83 | #659575 |
| 1.2.1 | Write the Dockerfiles for every service | 3 | 0.5 | #659576 |
| 1.2.2 | Walk through the booking flow from a fresh clone and record the steps | — | 0.33 | #659862 |
| **1.3** | **Write the plan and get it approved** | Plan, 10 | 2.66 | #659863 |
| 1.3.1 | Write the BRD and scope | Plan | 0.33 | #659864 |
| 1.3.2 | Write the WBS and the project plan | Plan | 0.33 | #659865 |
| 1.3.3 | Write the Technical Specification v1 and draw the architecture diagram v1 | Plan | 0.5 | #659866 |
| 1.3.4 | Build the Redmine plan and the checkpoint 1 evidence page | Plan | 0.5 | #659867 |
| 1.3.5 | Move the documents to the guideline names and split the ADRs into docs/adr/ | 10 | 1 | #661220 |
| **1.4** | **Prove AWS and Databricks access** | 2, 8 | 1.5 | #659868 |
| 1.4.1 | Set up AWS access and choose the region | 2 | 0.33 | #659869 |
| 1.4.2 | Generate real booking data with the app and export it to CSV | 8 | 0.5 | #659870 |
| 1.4.3 | Create the Databricks account and load the CSV into a volume and a table | 8 | 0.67 | #659871 |
| | **W1 total** | | **9.08** | #659091 |

## 2 W2 Put the platform live in DEV and PROD

| WBS | Story / Task | MH | Est. | Redmine |
|---|---|---|---|---|
| **2.1** | **DEV cluster runs on a VM built from code** | 1, 2, 3 | 9 | #661143 |
| 2.1.1 | Write the shared k3s install script with the Gateway API | 2, 3 | 3 | #661144 |
| 2.1.2 | Build the DEV VM from a Vagrantfile | 1, 2 | 2 | #661145 |
| 2.1.3 | Run the data stores as StatefulSets in DEV | 3 | 4 | #661146 |
| **2.2** | **PROD infrastructure is built from code on AWS** | 1, 2, 7 | 9 | #661147 |
| 2.2.1 | Create the state and data buckets, the network and the security group with Terraform (+ S3 step of the W1 data test) | 2, 7, 8 | 4 | #661148 |
| 2.2.2 | Create the server, volumes and IAM roles with Terraform | 1, 7 | 4 | #661149 |
| 2.2.3 | Create the ECR repositories and SSM parameters with Terraform | 2, 7 | 1 | #661150 |
| **2.3** | **Every service runs on Kubernetes, deployed by Argo CD** | 1, 2, 3, 4, 7 | 19 | #661151 |
| 2.3.1 | Run Jenkins on the DEV VM and push every image to ECR | 4 | 3 | #661152 |
| 2.3.2 | Write the Kustomize manifests and HTTPRoutes for every service | 3 | 4 | #661153 |
| 2.3.3 | Install Argo CD and Sealed Secrets in DEV | 3, 7 | 4 | #661154 |
| 2.3.4 | Install Argo CD and External Secrets in PROD | 1, 3, 7 | 4 | #661155 |
| 2.3.5 | Prove both environments rebuild from code and prepare the checkpoint 2 evidence | 2 | 4 | #661156 |
| | **W2 total** | | **37** | #661142 |

## 3 W3 Ship changes safely and see the platform's health

| WBS | Story / Task | MH | Est. | Redmine |
|---|---|---|---|---|
| **3.1** | **A change reaches PROD automatically and safely** | 4 | 13.5 | #661167 |
| 3.1.1 | Write the shared Jenkins pipeline with tests and security checks | 4, 7 | 4 | #661168 |
| 3.1.2 | Promote the same image from DEV to PROD with approval | 4 | 4 | #661169 |
| 3.1.3 | Release with an Argo Rollouts canary and automatic analysis | 4 | 4 | #661170 |
| 3.1.4 | Roll back a bad release without downtime | 4 | 1.5 | #661171 |
| **3.2** | **Every service's health is visible** | 5 | 5 | #661172 |
| 3.2.1 | Install the monitoring stack and Grafana dashboards | 5 | 4 | #661173 |
| 3.2.2 | Ship the logs to CloudWatch with Fluent Bit | 5 | 1 | #661174 |
| **3.3** | **Alerts fire before customers notice** | 5, 9 | 7 | #661175 |
| 3.3.1 | Create the SNS topic and send alerts to SNS email and Mailpit | 5 | 2.5 | #661176 |
| 3.3.2 | Measure the SLOs with burn-rate alerts | 5 | 1.5 | #661177 |
| 3.3.3 | Add the CloudWatch watchdog and the start/stop schedule, and prepare the checkpoint 3 evidence | 5, 9 | 3 | #661178 |
| **3.4** | **The daily data flow runs by itself** | 8 | 6.5 | #661179 |
| 3.4.1 | Export the day's data to S3 and Databricks with a CronJob | 8 | 3 | #661180 |
| 3.4.2 | Clean and report the data with a Databricks Asset Bundle | 8 | 3.5 | #661181 |
| | **W3 total** | | **32** | #661166 |

## 4 W4 Make the platform ready for handover and freeze the release

| WBS | Story / Task | MH | Est. | Redmine |
|---|---|---|---|---|
| **4.1** | **Data is protected and failures are rehearsed** | 6 | 12 | #661185 |
| 4.1.1 | Back up the databases to S3 | 6 | 4 | #661186 |
| 4.1.2 | Restore a database and time a full rebuild | 6 | 4 | #661187 |
| 4.1.3 | Run the failure tests and record the results | 6 | 3 | #661188 |
| 4.1.4 | Fix the booking-svc faults found by the failure tests and release the fix (added 23 Dec) | 6 | 1 | #664523 |
| **4.2** | **The platform is secure** | 7 | 6 | #661189 |
| 4.2.1 | Lock down traffic with NetworkPolicies and Pod Security | 7 | 4 | #661190 |
| 4.2.2 | Review IAM, secrets and image scans | 7 | 2 | #661191 |
| **4.3** | **The daily business report can be trusted** | 8 | 4 | #661192 |
| 4.3.1 | Prove failure alerts, re-runs and backfills | 8 | 2 | #661193 |
| 4.3.2 | Rebuild silver and gold from raw and finish the dashboard | 8 | 2 | #661194 |
| **4.4** | **Cost is known and the handover documents are ready** | 9, 10 | 8 | #661195 |
| 4.4.1 | Write the cost report | 9 | 1 | #661196 |
| 4.4.2 | Write the operations runbook | 10 | 2 | #661197 |
| 4.4.3 | Write the recovery plan and test report | 6, 10 | 2 | #661198 |
| 4.4.4 | Finish the technical specification, decision records and checkpoint 4 evidence | 10 | 3 | #661199 |
| **4.5** | **The final release is frozen and declared** | All | 3 | #661200 |
| 4.5.1 | Re-check every must-have in PROD and fix what broke | All | 1 | #661201 |
| 4.5.2 | Tag v1.0.0 and write the release declaration | All | 2 | #661202 |
| | **W4 total** | | **33** | #661184 |

## 5 W5 Present and hand over

| WBS | Story / Task | MH | Est. | Redmine |
|---|---|---|---|---|
| **5.1** | **The platform is handed over and removed** | All | 3 | #661204 |
| 5.1.1 | Present the platform and start the destroy live | All | 1 | #661206 |
| 5.1.2 | Prove nothing billable is left and close the project | 9 | 2 | #661207 |
| | **W5 total** | | **3** | #661203 |

## Totals

| Epic | Stories | Tasks | Estimate |
|---|---|---|---|
| 1 W1 | 4 | 18 | 9.08 h |
| 2 W2 | 3 | 11 | 37 h |
| 3 W3 | 4 | 11 | 32 h |
| 4 W4 | 5 | 14 | 33 h |
| 5 W5 | 1 | 2 | 3 h |
| **All** | **17** | **56** | **114.08 h** |

Recurring work, logged on the week's Epic rather than as tasks: daily Redmine updates, cost checks twice a week (Cost Explorer, `Owner = trainee-30246`), and stopping the server every evening and before weekends and holidays (by hand until the schedule exists on 18 Dec).

## Must-have coverage

| # | Must-have | Delivered by |
|---|---|---|
| 1 | DEV and PROD | 2.1.2, 2.2.2, 2.3.3, 2.3.4 |
| 2 | Everything as code | 1.4.1, 2.1.1, 2.1.2, 2.2.1–2.2.3, 2.3.5 |
| 3 | Kubernetes | 1.2.1, 2.1.1, 2.1.3, 2.3.2–2.3.4 |
| 4 | Safe releases | 2.3.1, 3.1.1–3.1.4 |
| 5 | Health and alerts | 3.2.1, 3.2.2, 3.3.1–3.3.3 |
| 6 | Backup and recovery | 4.1.1–4.1.3, 4.4.3 |
| 7 | Security | 2.2.1–2.2.3, 2.3.3, 2.3.4, 3.1.1, 4.2.1, 4.2.2 |
| 8 | Data report | 1.1.8, 1.4.2, 1.4.3, 2.2.1, 3.4.1, 3.4.2, 4.3.1, 4.3.2 |
| 9 | Cost | 3.3.3, 4.4.1, 5.1.2 |
| 10 | Documents | 1.3.1–1.3.5, 4.4.2–4.4.4 |
