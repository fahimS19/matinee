// Shapes of the JSON the backend returns (ARCHITECTURE.md §2.4).

export type Movie = {
  id: string;
  title: string;
  genre: string[];
  durationMin: number;
  rating: string;
  posterUrl: string;
};

export type MovieDetail = Movie & { synopsis: string };

export type Layout = { rows: number; seatsPerRow: number };

export type Show = {
  id: string;
  movieId: string;
  movieTitle: string;
  hallId: string;
  startsAt: string; // ISO 8601 UTC
  priceCents: number;
  currency: string;
  layout: Layout;
  capacity: number;
};

export type SeatState = "AVAILABLE" | "HELD" | "BOOKED";

export type SeatMap = {
  showId: string;
  layout: Layout;
  seats: { id: string; state: SeatState }[];
};

export type Hold = { holdId: string; expiresAt: string };

export type Booking = {
  id: string;
  userId: string;
  showId: string;
  movieId: string;
  movieTitle: string;
  showStartsAt: string;
  seats: string[];
  seatCount: number;
  amountCents: number;
  currency: string;
  status: "PENDING" | "CONFIRMED" | "FAILED";
  paymentId: string | null;
  createdAt: string;
  updatedAt: string;
};

export type LoginResult = { token: string; expiresAt: string };

export type Me = { id: string; email: string; name: string; createdAt: string };
