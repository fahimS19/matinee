# ADR-004 RabbitMQ for background work

- **Problem:** Sending the e-ticket must not block or fail the booking.
- **Options:** Kafka; NATS JetStream; RabbitMQ; Redis Streams.
- **Decision:** RabbitMQ: topic exchange `matinee.events`, durable queue, persistent messages, publisher confirms, manual acks, dead-letter queue, memory watermark.
- **Why:** Widely used, well documented, right fit for task queues. Kafka needs ~1 GiB+ RAM for a few messages a minute. NATS is lighter but less familiar.
- **Consequences:** ~150–250 MiB RAM on PROD. Notification processing must be idempotent (by `eventId`).
