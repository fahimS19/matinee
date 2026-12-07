# ADR-026 Data generator drives the public API

- **Problem:** No real customers; reports need daily data.
- **Options:** Insert rows directly into databases; call the public API.
- **Decision:** `data-generator` CronJob registers users and makes holds and bookings through the gateway during working hours.
- **Why:** Realistic data and continuous end-to-end traffic that also exercises metrics, SLOs and the queue.
- **Consequences:** Generator traffic must be distinguishable in metrics (user agent `matinee-data-generator`).
