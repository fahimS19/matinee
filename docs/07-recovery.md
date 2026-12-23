# Matinee — Recovery Plan and Test Report

How each failure is recovered, how long it takes and how much data can be lost. Design: `ARCHITECTURE.md` §6.
Day-to-day steps: `06-runbook.md`.

Sections 1 and 2 (backup and restore procedure, recovery plan per scenario) and the restore drills in section 3
are written with #661198. Section 3.1 is written with #661188; the re-test after the fixes with #664523.

## 3. Test report

### 3.1 Failure tests (23 Dec 2026, PROD)

Run in PROD (one EC2 t3a.medium with k3s) from 10:03 to 11:12 Asia/Dhaka, while the data generator made real
bookings. During each test a probe on the laptop sent one HTTPS request to the public address about every 1.3 s
and logged the status code. Outage = from the first failed answer to the next good one. Times are Asia/Dhaka.

Before (10:03): 19 Argo CD Applications Synced and Healthy; booking-svc and catalog-svc 2 pods each, the other
services 1; 532 confirmed bookings, 0 unsent outbox rows, both queues empty; every alert rule inactive.

| # | Test | Outage seen by users | Recovery | Data | Alert emails |
|---|---|---|---|---|---|
| 1a | Delete one of the two booking-svc pods (10:18:54) | 1 of 352 requests failed (no answer, 10:19:02) | by itself; new pod ready in about 10 s | — | none |
| 1b | Delete the only user-svc pod (10:25:40) | 6.5 s, 5 × 503 | by itself | — | none (ServiceNotServing waits 2 min) |
| 2 | Delete `postgres-0` (10:33:03); a generator run starts at the same moment | 18.3 s on the seat map: 11 × 500, 3 × 503 | by itself; new pod ready after 12 s; no app pod restarted | 532 → 537 confirmed (the 10:30 run), none lost; the run started in the outage could not register a user and stopped before booking (exit 1) | BookingApiErrorBudgetBurn 10:34; JobFailed for that run |
| 3 | Stop notification-svc (Argo CD auto-sync off, scaled to 0 at 10:41:45); 5 generator runs | none for bookings: 20 confirmed, 3 declined, 2 abandoned | auto-sync back on at 10:51:59; pod up and queue empty at 10:52:37 (≤ 38 s) | events waited in `notification.booking-confirmed` (38 ready at the peak); 20 e-tickets for 20 bookings; dead-letter queue 0 | ServiceNotServing 10:44, resolved 10:54; QueueGrowing 10:50, resolved 10:55 |
| 4 | Delete `rabbitmq-0` (11:02:53) during a generator run | none for bookings: 4 confirmed, 1 abandoned | by itself; outbox empty at 11:03:25 (32 s after the delete) | up to 4 events waited in the outbox, then all sent; 566 confirmed, 4 more e-tickets, queue 0 | none |
| 5 | Reboot the server (`aws ec2 reboot-instances`, 11:06:15) | 104.8 s (11:06:21 → 11:08:06): 17 × no answer, 4 × 502, 6 × 503 | by itself; all 19 Applications Healthy by 11:10:25 (≤ 4 min 10 s) | none lost; a run after the reboot made 5 bookings (571 confirmed), queue 0 | no new alert; JobFailed of test 2 sent again |
| 6 | Bad release (17 Dec, #661171): booking-svc with a wrong `CATALOG_URL` | none: the stable pods answered throughout | by itself; canary stopped at 20 %, traffic back to stable in about 90 s | — | — |
| 7 | Full rebuild (22 Dec, #661187) | until rebuilt | `terraform apply` + Argo CD + restore Job, about 15 min | 0 rows lost against the last backup | — |

Found:

- Two pods are not quite zero downtime: when a booking-svc pod was deleted, the gateway still sent one request to
  it while it shut down. A short `preStop` sleep would close the gap; not changed before the freeze.
- A service with one pod (user-svc, payment-svc, notification-svc, frontend) is unavailable for a few seconds
  when its pod is replaced.
- A plain `kubectl scale` cannot stop a service in PROD: Argo CD self-heal on `root` and on the service's
  Application puts it back within seconds. Steps: `06-runbook.md` §10.
- Alertmanager keeps no state over a restart, so an alert still firing after the reboot (JobFailed counts Jobs of
  the last hour) was emailed again.
- The 09:00 scheduled generator run on 23 Dec failed: it started while the server was still starting.
- A pod `rabbitmq-import-definitions-…` left in Error by the 22 Dec rebuild (its retry Completed); harmless.
- Two faults in booking-svc, fixed the same day (below): the seat map answered 500 instead of 503 while
  PostgreSQL was down (test 2), and both booking-svc pods sent the same outbox rows (test 3: 38 messages for 20
  bookings; notification-svc dropped the copies by `eventId`, so no extra e-ticket was sent).

Fixed and re-tested (23 Dec 16:43–16:54, PROD, #664523): `booking-svc:4d42bf1` released through Jenkins build #61
and the canary (ADR-073 for the outbox; the seat map now answers 503 `DEPENDENCY_UNAVAILABLE` when PostgreSQL or
Redis is down).

| Re-test | Before the fix | After the fix |
|---|---|---|
| Delete `postgres-0` with the probe on the seat map | 18.3 s: 11 × 500, 3 × 503 | 19.2 s (16:47:54 → 16:48:14): 13 × 503, 0 × 500; new pod ready after 13 s |
| Bookings with both booking-svc pods running the relay | the same rows sent by both pods | `fx-outbox-2`: 5 `event published` lines from the two pods, 0 event IDs sent twice, 5 rows published, 0 waiting |

How to repeat (PROD shell, `k` = `sudo k3s kubectl`; laptop for the reboot):

```bash
# 1  delete one app pod
k -n matinee delete $(k -n matinee get pods -l app.kubernetes.io/name=booking-svc -o name | head -1) --wait=false
# 2  kill PostgreSQL while bookings are made
k -n data delete pod postgres-0 --wait=false; k -n matinee create job --from=cronjob/data-generator ft-pg-1
# 3  stop notification-svc: 06-runbook.md §10, then make bookings
k -n matinee create job --from=cronjob/data-generator ft-notif-1
# 4  kill RabbitMQ while bookings are made
k -n data delete pod rabbitmq-0 --wait=false; k -n matinee create job --from=cronjob/data-generator ft-rabbit-1
# 5  reboot (laptop)
aws ec2 reboot-instances --region us-east-1 --instance-ids i-0f1473b1be016485e
```

Checks used after each test:

```bash
k -n argocd get applications                       # all Synced, Healthy
k -n data exec postgres-0 -- psql -U postgres -d bookings -tAc \
  "select (select count(*) from bookings where status='CONFIRMED'), (select count(*) from outbox where published_at is null)"
k -n data exec rabbitmq-0 -- rabbitmqctl -q list_queues name messages_ready messages_unacknowledged
k -n matinee logs -l app.kubernetes.io/name=notification-svc --tail=-1 | grep -c 'e-ticket (log delivery)'
```
