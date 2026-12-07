# ADR-007 Redis for seat holds

- **Problem:** Two customers can pick the same seat while one is still paying.
- **Options:** Hold rows in PostgreSQL with expiry + cleanup job; Redis keys with TTL.
- **Decision:** Redis `SET seat:{showId}:{seatId} <holdId> NX EX 300`; `UNIQUE(show_id, seat_id)` in PostgreSQL as the final guard.
- **Why:** Atomic "only if free" and automatic expiry in one command, sub-millisecond, no cleanup code.
- **Consequences:** Holds are lost if Redis restarts (acceptable: customer re-selects). Redis is not backed up.
