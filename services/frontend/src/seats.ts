// Seat ids and selection rules. Ids are row letter + number (A1 … H10, §2.5).
import type { Layout, SeatMap, SeatState } from "./types";

// booking-svc accepts 1–6 seats per hold (§2.4).
export const MAX_SEATS = 6;

// One array of seat ids per row: [["A1", "A2", …], ["B1", …], …].
export function seatRows(layout: Layout): string[][] {
  const rows: string[][] = [];
  for (let r = 0; r < layout.rows; r++) {
    const letter = String.fromCharCode(65 + r); // 65 = "A"
    const row: string[] = [];
    for (let n = 1; n <= layout.seatsPerRow; n++) {
      row.push(`${letter}${n}`);
    }
    rows.push(row);
  }
  return rows;
}

// Hall order: by row letter, then by number (A2 before A10).
export function compareSeats(a: string, b: string): number {
  if (a[0] !== b[0]) {
    return a[0] < b[0] ? -1 : 1;
  }
  return Number(a.slice(1)) - Number(b.slice(1));
}

// Adds or removes a seat. At the limit, adding returns the same array, which
// the page uses to tell the user why nothing happened.
export function toggleSeat(selected: string[], seat: string): string[] {
  if (selected.includes(seat)) {
    return selected.filter((s) => s !== seat);
  }
  if (selected.length >= MAX_SEATS) {
    return selected;
  }
  return [...selected, seat].sort(compareSeats);
}

export function seatStates(map: SeatMap): Record<string, SeatState> {
  const states: Record<string, SeatState> = {};
  for (const seat of map.seats) {
    states[seat.id] = seat.state;
  }
  return states;
}
