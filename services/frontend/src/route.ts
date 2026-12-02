// Hash routes, e.g. #/movies/mv-001?date=2026-12-03. The part after "#" never
// reaches the server, so nginx only ever has to serve index.html.
export type Route =
  | { name: "movies" }
  | { name: "movie"; movieId: string; date: string | null }
  | { name: "seats"; showId: string; seats: string[] }
  | { name: "checkout" }
  | { name: "booking"; bookingId: string }
  | { name: "bookings" }
  | { name: "login"; next: string | null }
  | { name: "register"; next: string | null }
  | { name: "notFound" };

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const SEAT = /^[A-Z][1-9]\d?$/;

export function parseRoute(hash: string): Route {
  const raw = hash.startsWith("#") ? hash.slice(1) : hash;
  const [path, query = ""] = raw.split("?", 2);
  const params = new URLSearchParams(query);

  let parts: string[];
  try {
    parts = path.split("/").filter((p) => p !== "").map(decodeURIComponent);
  } catch {
    return { name: "notFound" }; // malformed %-escape
  }

  const [first, second] = parts;
  if (parts.length === 0 || (parts.length === 1 && first === "movies")) {
    return { name: "movies" };
  }
  if (parts.length === 2 && first === "movies") {
    const date = params.get("date");
    return { name: "movie", movieId: second, date: date !== null && DATE.test(date) ? date : null };
  }
  if (parts.length === 2 && first === "shows") {
    const seats = (params.get("seats") ?? "").split(",").filter((s) => SEAT.test(s));
    return { name: "seats", showId: second, seats };
  }
  if (parts.length === 1 && first === "checkout") {
    return { name: "checkout" };
  }
  if (parts.length === 1 && first === "bookings") {
    return { name: "bookings" };
  }
  if (parts.length === 2 && first === "bookings") {
    return { name: "booking", bookingId: second };
  }
  if (parts.length === 1 && (first === "login" || first === "register")) {
    return { name: first, next: safeNext(params.get("next")) };
  }
  return { name: "notFound" };
}

// After login we only ever go to another hash route of this app.
function safeNext(next: string | null): string | null {
  return next !== null && next.startsWith("#/") ? next : null;
}

const e = encodeURIComponent;

export const hrefs = {
  movies: () => "#/movies",
  movie: (movieId: string, date?: string) => `#/movies/${e(movieId)}${date ? `?date=${date}` : ""}`,
  seats: (showId: string, seats: string[] = []) =>
    `#/shows/${e(showId)}${seats.length > 0 ? `?seats=${seats.join(",")}` : ""}`,
  checkout: () => "#/checkout",
  booking: (bookingId: string) => `#/bookings/${e(bookingId)}`,
  bookings: () => "#/bookings",
  login: (next?: string | null) => `#/login${next ? `?next=${e(next)}` : ""}`,
  register: (next?: string | null) => `#/register${next ? `?next=${e(next)}` : ""}`,
};

export function navigate(hash: string): void {
  window.location.hash = hash;
}
