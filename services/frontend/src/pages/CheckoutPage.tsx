import { useEffect, useState, type FormEvent } from "react";
import { ApiError, createBooking, createHold, releaseHold } from "../api";
import { ErrorBox } from "../components/ErrorBox";
import { describeError } from "../errors";
import { formatBDT, formatCountdown, formatDateTime } from "../format";
import { hrefs, navigate } from "../route";
import { clearPendingHold, loadPendingHold, savePendingHold, type PendingHold, type Session } from "../session";

const CARD = /^\d{13,19}$/;

export function CheckoutPage({ session }: { session: Session }) {
  const [hold, setHold] = useState<PendingHold | null>(() => loadPendingHold());
  const [now, setNow] = useState(() => Date.now());
  const [card, setCard] = useState("");
  const [cardHint, setCardHint] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Tick once a second for the countdown.
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  if (hold === null) {
    return (
      <section>
        <h1>Checkout</h1>
        <p>You have no seats on hold.</p>
        <a href={hrefs.movies()}>Browse movies</a>
      </section>
    );
  }
  const h = hold;
  const msLeft = Date.parse(h.expiresAt) - now;
  const backToSeats = hrefs.seats(h.showId, h.seats);

  async function onPay(event: FormEvent) {
    event.preventDefault();
    const cardNumber = card.replace(/\s/g, "");
    if (!CARD.test(cardNumber)) {
      setCardHint(true);
      return;
    }
    setCardHint(false);
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const booking = await createBooking(session.token, h.holdId, cardNumber);
      clearPendingHold();
      navigate(hrefs.booking(booking.id));
    } catch (err) {
      if (err instanceof ApiError && err.code === "PAYMENT_DECLINED") {
        await holdAgain(err);
      } else {
        const next = describeError(err).action;
        if (next === "back-to-seats" || next === "refresh-seats") {
          clearPendingHold(); // this hold can't be paid any more
        }
        setError(err);
      }
    } finally {
      setBusy(false);
    }
  }

  // booking-svc releases the hold when a card is declined (§2.6), so to let
  // the user try another card we hold the same seats again.
  async function holdAgain(declined: ApiError) {
    setCard("");
    try {
      const again = await createHold(session.token, h.showId, h.seats);
      const next = { ...h, holdId: again.holdId, expiresAt: again.expiresAt };
      savePendingHold(next);
      setHold(next);
      setError(declined);
      setNotice("Your seats are held again for 5 minutes.");
    } catch (err) {
      clearPendingHold();
      setError(err); // e.g. SEAT_TAKEN: someone took a seat in the meantime
    }
  }

  async function onCancel() {
    setBusy(true);
    setError(null);
    try {
      await releaseHold(session.token, h.holdId);
    } catch (err) {
      // 404: the hold already expired, which is what Cancel wants anyway.
      if (!(err instanceof ApiError && err.code === "NOT_FOUND")) {
        setError(err);
        setBusy(false);
        return;
      }
    }
    clearPendingHold();
    navigate(hrefs.seats(h.showId));
  }

  const action = error === null ? null : describeError(error).action;

  return (
    <section>
      <h1>Checkout</h1>
      <p>
        <strong>{h.movieTitle}</strong>, {formatDateTime(h.startsAt)}
      </p>
      <p>
        Seats {h.seats.join(", ")} · total <strong>{formatBDT(h.priceCents * h.seats.length)}</strong>
      </p>
      <p className={msLeft > 60_000 ? "countdown" : "countdown urgent"}>
        {msLeft > 0 ? `Seats held for ${formatCountdown(msLeft)}` : "Your hold has run out. You can still try to pay; you will be told if the seats are gone."}
      </p>

      {error !== null && (
        <ErrorBox error={error}>
          {(action === "back-to-seats" || action === "refresh-seats") && <a href={backToSeats}>Pick seats again</a>}
          {action === "retry" && (
            <>
              {/* After a 503 or a lost answer the hold may be gone, or the booking may have gone through. */}
              <a href={hrefs.bookings()}>Check my bookings</a>
              <a href={backToSeats}>Back to seats</a>
            </>
          )}
        </ErrorBox>
      )}
      {notice && <p className="notice">{notice}</p>}

      <form className="card-form" onSubmit={onPay}>
        <label>
          Card number
          <input
            value={card}
            onChange={(e) => setCard(e.target.value)}
            inputMode="numeric"
            autoComplete="off"
            placeholder="4111 1111 1111 1111"
          />
        </label>
        <p className={cardHint ? "hint error-text" : "hint"}>
          Test cards: any 13–19 digits are approved; 4000000000000002 is declined.
        </p>
        <div className="actions">
          <button className="primary" type="submit" disabled={busy}>
            Pay {formatBDT(h.priceCents * h.seats.length)}
          </button>
          <button type="button" disabled={busy} onClick={onCancel}>
            Cancel
          </button>
        </div>
      </form>
    </section>
  );
}
