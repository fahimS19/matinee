// The only place that talks to the backend. Every call:
// - goes to a relative /api/... path (same origin: the Gateway in DEV/PROD,
//   the Vite proxy locally), so there is no base URL to configure and no CORS;
// - sends a fresh X-Request-ID, so an error on screen can be found in the logs;
// - turns a failure into an ApiError carrying that request id.
import type { Booking, Hold, LoginResult, Me, Movie, MovieDetail, SeatMap, Show } from "./types";

export class ApiError extends Error {
  // status 0 means no HTTP answer at all (network down, server unreachable).
  readonly status: number;
  readonly code: string;
  readonly requestId: string;

  constructor(status: number, code: string, message: string, requestId: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

// Called when a request that carried a token gets 401: the session is over.
// The App registers the real handler (drop the token, go to login).
let unauthorizedHandler: () => void = () => {};

export function setUnauthorizedHandler(handler: () => void): void {
  unauthorizedHandler = handler;
}

// crypto.randomUUID() exists only in a "secure context" (HTTPS or localhost).
// DEV is served over plain http://matinee.local, so fall back to building a
// version 4 UUID from crypto.getRandomValues(), which works everywhere.
export function newRequestId(): string {
  if (typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40; // version 4
  b[8] = (b[8] & 0x3f) | 0x80; // RFC 4122 variant
  const hex = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

type Options = { token?: string | null; body?: unknown };

export async function request<T>(method: string, path: string, options: Options = {}): Promise<T> {
  const requestId = newRequestId();
  const headers: Record<string, string> = { Accept: "application/json", "X-Request-ID": requestId };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`;
  }

  let response: Response;
  let text: string;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
    text = await response.text();
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "The server could not be reached.", requestId);
  }

  // A proxy or gateway error page is not JSON; treat it as "no body".
  let data: unknown = null;
  if (text !== "") {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && options.token) {
      unauthorizedHandler();
    }
    const body = errorBody(data);
    throw new ApiError(
      response.status,
      body?.code ?? `HTTP_${response.status}`,
      body?.message ?? `Request failed with status ${response.status}.`,
      requestId,
    );
  }
  return data as T;
}

// Reads the {"error":{"code","message"}} body all services return (§2.2).
function errorBody(data: unknown): { code: string; message: string } | null {
  if (typeof data !== "object" || data === null || !("error" in data)) {
    return null;
  }
  const error = (data as { error: unknown }).error;
  if (typeof error !== "object" || error === null) {
    return null;
  }
  const { code, message } = error as { code?: unknown; message?: unknown };
  if (typeof code !== "string") {
    return null;
  }
  return { code, message: typeof message === "string" ? message : code };
}

const id = encodeURIComponent;

// user-svc
export const register = (email: string, password: string, name: string) =>
  request<{ id: string; email: string }>("POST", "/api/users/register", { body: { email, password, name } });
export const login = (email: string, password: string) =>
  request<LoginResult>("POST", "/api/users/login", { body: { email, password } });
export const getMe = (token: string) => request<Me>("GET", "/api/users/me", { token });

// catalog-svc
export const listMovies = () => request<Movie[]>("GET", "/api/catalog/movies");
export const getMovie = (movieId: string) => request<MovieDetail>("GET", `/api/catalog/movies/${id(movieId)}`);
export const listMovieShows = (movieId: string, date: string) =>
  request<Show[]>("GET", `/api/catalog/movies/${id(movieId)}/shows?date=${id(date)}`);
export const getShow = (showId: string) => request<Show>("GET", `/api/catalog/shows/${id(showId)}`);

// booking-svc
export const getSeatMap = (showId: string) => request<SeatMap>("GET", `/api/booking/shows/${id(showId)}/seats`);
export const createHold = (token: string, showId: string, seats: string[]) =>
  request<Hold>("POST", "/api/booking/holds", { token, body: { showId, seats } });
export const releaseHold = (token: string, holdId: string) =>
  request<void>("DELETE", `/api/booking/holds/${id(holdId)}`, { token });
export const createBooking = (token: string, holdId: string, cardNumber: string) =>
  request<Booking>("POST", "/api/booking/bookings", { token, body: { holdId, cardNumber } });
export const listBookings = (token: string) => request<Booking[]>("GET", "/api/booking/bookings", { token });
export const getBooking = (token: string, bookingId: string) =>
  request<Booking>("GET", `/api/booking/bookings/${id(bookingId)}`, { token });
