import { seatRows } from "../seats";
import type { Layout, SeatState } from "../types";

type Props = {
  layout: Layout;
  states: Record<string, SeatState>;
  selected: string[];
  onToggle: (seat: string) => void;
};

// One button per seat, built from the layout. Only AVAILABLE seats can be
// clicked; the CSS class gives each state its own look.
export function SeatGrid({ layout, states, selected, onToggle }: Props) {
  return (
    <div className="seat-area">
      <div className="screen">Screen</div>
      <div className="seat-grid" style={{ gridTemplateColumns: `1.5rem repeat(${layout.seatsPerRow}, 1fr)` }}>
        {seatRows(layout).map((row) => [
          <span key={row[0][0]} className="row-label">
            {row[0][0]}
          </span>,
          ...row.map((seat) => {
            const state = states[seat] ?? "BOOKED"; // unknown to booking-svc: not bookable
            const isSelected = selected.includes(seat);
            const look = isSelected ? "selected" : state.toLowerCase();
            return (
              <button
                key={seat}
                type="button"
                className={`seat seat-${look}`}
                data-seat={seat}
                title={`${seat}: ${isSelected ? "selected" : state.toLowerCase()}`}
                aria-pressed={isSelected}
                disabled={state !== "AVAILABLE"}
                onClick={() => onToggle(seat)}
              >
                {seat.slice(1)}
              </button>
            );
          }),
        ])}
      </div>
      <ul className="legend">
        <li>
          <span className="seat seat-available" /> Available
        </li>
        <li>
          <span className="seat seat-selected" /> Your pick
        </li>
        <li>
          <span className="seat seat-held" /> Held
        </li>
        <li>
          <span className="seat seat-booked" /> Booked
        </li>
      </ul>
    </div>
  );
}
