import { useEffect, useState } from "react";
import { createHold, getSeatMap, getShow } from "../api";
import { ErrorBox } from "../components/ErrorBox";
import { SeatGrid } from "../components/SeatGrid";
import { describeError } from "../errors";
import { formatBDT, formatDateTime } from "../format";
import { hrefs, navigate } from "../route";
import { MAX_SEATS, seatStates, toggleSeat } from "../seats";
import { savePendingHold, type Session } from "../session";
import { useLoad } from "../useLoad";

type Props = { showId: string; initialSeats: string[]; session: Session | null };

export function SeatsPage({ showId, initialSeats, session }: Props) {
  // The seat map first: if catalog-svc is down, booking-svc answers 503 and
  // logs our request id, so the id on screen can be found in its log.
  const data = useLoad(async () => {
    const map = await getSeatMap(showId);
    const show = await getShow(showId);
    return { map, show };
  }, [showId]);

  const [selected, setSelected] = useState<string[]>(initialSeats);
  const [limitHit, setLimitHit] = useState(false);
  const [holdError, setHoldError] = useState<unknown>(null);
  const [holding, setHolding] = useState(false);

  // Whenever a fresh seat map arrives, drop picks that are no longer free.
  useEffect(() => {
    if (data.data === null) {
      return;
    }
    const states = seatStates(data.data.map);
    setSelected((current) => current.filter((seat) => states[seat] === "AVAILABLE"));
  }, [data.data]);

  if (data.data === null) {
    return data.error !== null ? (
      <ErrorBox error={data.error}>
        <button onClick={data.reload}>Try again</button>
      </ErrorBox>
    ) : (
      <p>Loading…</p>
    );
  }
  const { map, show } = data.data;

  function onToggle(seat: string) {
    const next = toggleSeat(selected, seat);
    setLimitHit(next === selected); // same array back = the limit stopped it
    setSelected(next);
  }

  async function onHold() {
    if (session === null) {
      // Log in first, then come back to this show with the same seats picked.
      navigate(hrefs.login(hrefs.seats(showId, selected)));
      return;
    }
    setHolding(true);
    setHoldError(null);
    try {
      const hold = await createHold(session.token, showId, selected);
      savePendingHold({
        holdId: hold.holdId,
        expiresAt: hold.expiresAt,
        showId,
        seats: selected,
        movieTitle: show.movieTitle,
        startsAt: show.startsAt,
        priceCents: show.priceCents,
      });
      navigate(hrefs.checkout());
    } catch (error) {
      setHoldError(error);
      if (describeError(error).action === "refresh-seats") {
        data.reload();
      }
    } finally {
      setHolding(false);
    }
  }

  return (
    <section>
      <p>
        <a href={hrefs.movie(show.movieId)}>← {show.movieTitle}</a>
      </p>
      <h1>{show.movieTitle}</h1>
      <p className="muted">
        {formatDateTime(show.startsAt)} · {show.hallId} · {formatBDT(show.priceCents)} per seat
      </p>

      {data.error !== null && (
        <ErrorBox error={data.error}>
          <button onClick={data.reload}>Try again</button>
        </ErrorBox>
      )}

      <SeatGrid layout={map.layout} states={seatStates(map)} selected={selected} onToggle={onToggle} />

      <div className="seat-summary">
        <p>
          {selected.length === 0 ? "Pick 1–6 seats." : `Seats ${selected.join(", ")} · total ${formatBDT(show.priceCents * selected.length)}`}
        </p>
        {limitHit && <p className="hint">You can pick at most {MAX_SEATS} seats.</p>}
        {holdError !== null && <ErrorBox error={holdError} />}
        <div className="actions">
          <button className="primary" disabled={selected.length === 0 || holding} onClick={onHold}>
            {session === null ? "Log in to hold seats" : "Hold seats"}
          </button>
          <button disabled={data.loading} onClick={data.reload}>
            Refresh
          </button>
        </div>
      </div>
    </section>
  );
}
