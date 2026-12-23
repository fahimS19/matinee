# ADR-038 Transactional outbox for `booking.confirmed`

- **Problem:** When a booking is confirmed, booking-svc must change PostgreSQL (status `CONFIRMED`) and send a message to RabbitMQ. These are two systems with no shared transaction. Publishing after the commit loses the event if the process dies in between, or if RabbitMQ is down. Publishing before the commit can announce a booking that then rolls back. RabbitMQ being down must also not stop bookings (ADR-004).
- **Options:** Publish right after the commit and accept the rare loss; publish inside the request and fail the booking when RabbitMQ is down; transactional outbox; change data capture (Debezium) from the PostgreSQL log.
- **Decision:** Transactional outbox in booking-svc.
  - The confirm transaction also inserts the event into table `outbox(id = eventId, routing_key, payload json, created_at, published_at)`.
  - A background loop in the same process reads unpublished rows every second (oldest first, at most 50) and publishes each to `matinee.events` (persistent, publisher confirms). It sets `published_at` only after the confirm.
  - On failure it reconnects with backoff (1 s doubling to 30 s).
  - booking-svc declares only the exchange (durable topic), when the loop first connects.
  - The `booking_outbox_pending` gauge shows rows waiting. `/readyz` does not check RabbitMQ.
- **Why:** The booking and its event are saved atomically, so no event is lost and none is invented. Bookings keep working while RabbitMQ is down, and events go out when it returns. It is one table and ~100 lines of plain Go. CDC needs Kafka Connect/Debezium, far beyond the memory budget.
- **Consequences:**
  - Delivery is at-least-once: a crash between the confirm and `published_at` re-sends the event, so notification-svc must deduplicate by `eventId` (already required by ADR-004).
  - Events are delayed by up to about a second, longer during an outage.
  - With two replicas, both relays may read the same row at the same moment and send it twice. This is also covered by deduplication, so no row locking (`FOR UPDATE SKIP LOCKED`) is added.
  - Published rows stay in the table (small; a cleanup can be added later).
  - The exchange drops a message no queue is bound to, so the queue must exist (declared by notification-svc) before events matter.
- **Changed by ADR-073 (23 Dec 2026):** the two relays did send most rows twice (failure test 3: 38 messages for 20 bookings). Each relay round now locks its rows with `FOR UPDATE SKIP LOCKED` in one transaction, so a row is sent by one relay.
