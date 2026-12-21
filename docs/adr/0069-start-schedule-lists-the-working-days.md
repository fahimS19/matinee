# ADR-069 The start schedule lists the remaining working days, so holidays are skipped

- **Problem:**
  - ADR-056 starts PROD at 09:00 Monday to Friday. On Wednesday 16 Dec (Victory Day, a holiday) the schedule started it at 09:00:16 and stopped it at 19:00:18. The Checkpoint 3 review (3.1) asks that the schedule skip holidays; the same rule would start PROD on Friday 25 Dec (Christmas).
- **Options:**
  - (a) Keep MON-FRI and disable the start schedule by hand before a holiday.
  - (b) A holiday check: a Lambda or a second schedule that reads a holiday list.
  - (c) Write the remaining working days into the start expression.
- **Decision:** (c). `start_cron` default `cron(0 9 21-24,28-29 12 ? 2026)`: Mon 21 to Thu 24 Dec and Mon 28 to Tue 29 Dec, 09:00 Asia/Dhaka. The stop stays `cron(0 19 ? * MON-FRI *)`.
- **Why:**
  - Only six working days are left before the server is destroyed on 28 or 29 Dec, and only one of them falls in a holiday week. A list is shorter than any holiday logic and is readable in one line.
  - (a) is the manual step the review found. (b) adds a function, a role and a data file for one date.
  - Stopping a stopped instance changes nothing, so the stop needs no list; and it still stops a server that was started by hand on any weekday.
- **Consequences:**
  - The project ends on 29 Dec, so the schedule starts nothing after that date. If the project were extended, the list would need new dates.
  - A start by hand is still possible (for example for a fix), and the 19:00 stop still applies on weekdays. Over the weekend and on 25 Dec, a server started by hand would stay on until stopped by hand.
  - ADR-056 stays Accepted for everything else.
  - Applied 21 Dec (`terraform apply`, 1 changed): the start schedule reads `cron(0 9 21-24,28-29 12 ? 2026)` Asia/Dhaka in AWS.
