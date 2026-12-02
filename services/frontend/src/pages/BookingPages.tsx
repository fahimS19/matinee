import { getBooking, listBookings } from "../api";
import { ErrorBox } from "../components/ErrorBox";
import { formatBDT, formatDateTime } from "../format";
import { hrefs } from "../route";
import type { Session } from "../session";
import type { Booking } from "../types";
import { useLoad } from "../useLoad";

// Shown after a successful payment.
export function ConfirmationPage({ bookingId, session }: { bookingId: string; session: Session }) {
  const booking = useLoad(() => getBooking(session.token, bookingId), [bookingId, session.token]);

  if (booking.error !== null) {
    return (
      <ErrorBox error={booking.error}>
        <button onClick={booking.reload}>Try again</button>
      </ErrorBox>
    );
  }
  if (booking.data === null) {
    return <p>Loading…</p>;
  }
  const b = booking.data;
  return (
    <section>
      <h1>{b.status === "CONFIRMED" ? "You're booked!" : `Booking ${b.status.toLowerCase()}`}</h1>
      <BookingDetails booking={b} />
      {b.status === "CONFIRMED" && <p>Your e-ticket is on its way to your email.</p>}
      <p className="muted">Booking id: {b.id}</p>
      <div className="actions">
        <a href={hrefs.bookings()}>My bookings</a>
        <a href={hrefs.movies()}>Book another movie</a>
      </div>
    </section>
  );
}

// The caller's bookings; booking-svc already returns them newest first.
export function BookingsPage({ session }: { session: Session }) {
  const bookings = useLoad(() => listBookings(session.token), [session.token]);

  return (
    <section>
      <h1>My bookings</h1>
      {bookings.error !== null && (
        <ErrorBox error={bookings.error}>
          <button onClick={bookings.reload}>Try again</button>
        </ErrorBox>
      )}
      {bookings.loading && bookings.data === null && <p>Loading…</p>}
      {bookings.data !== null && bookings.data.length === 0 && (
        <p>
          No bookings yet. <a href={hrefs.movies()}>Browse movies</a>
        </p>
      )}
      {bookings.data !== null && bookings.data.length > 0 && (
        <ul className="bookings">
          {bookings.data.map((b) => (
            <li key={b.id}>
              <a href={hrefs.booking(b.id)}>
                <BookingDetails booking={b} />
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function BookingDetails({ booking: b }: { booking: Booking }) {
  return (
    <div className="booking">
      <p>
        <strong>{b.movieTitle}</strong> <span className={`status status-${b.status.toLowerCase()}`}>{b.status}</span>
      </p>
      <p>{formatDateTime(b.showStartsAt)}</p>
      <p>
        {/* A FAILED booking has no seat rows left, only the count (§2.4). */}
        {b.seats.length > 0 ? `Seats ${b.seats.join(", ")}` : `${b.seatCount} seat(s)`} · {formatBDT(b.amountCents)}
      </p>
      <p className="muted">Booked {formatDateTime(b.createdAt)}</p>
    </div>
  );
}
