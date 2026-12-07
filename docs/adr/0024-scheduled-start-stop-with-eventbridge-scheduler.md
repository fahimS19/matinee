# ADR-024 Scheduled start/stop with EventBridge Scheduler

- **Problem:** Server must stop every evening and start every working day, automatically.
- **Options:** Lambda + EventBridge rule; EventBridge Scheduler universal targets.
- **Decision:** EventBridge Scheduler: start 09:00, stop 19:00 Asia/Dhaka, Mon–Fri, via `role-scheduler`.
- **Why:** No code to maintain; time zone support built in.
- **Consequences:** Public IP changes each start (ADR-014); scheduled jobs (backup, export) run before 19:00.
