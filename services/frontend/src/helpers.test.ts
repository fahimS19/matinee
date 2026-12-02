// Pure helpers: routes, seats, Dhaka time, BDT, error messages, session.
import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import { describeError } from "./errors";
import { dhakaDate, formatBDT, formatCountdown, formatDateTime, formatDay, formatTime, nextDhakaDays } from "./format";
import { hrefs, parseRoute } from "./route";
import { compareSeats, MAX_SEATS, seatRows, toggleSeat } from "./seats";
import { loadSession, saveSession } from "./session";

describe("parseRoute", () => {
  it("maps each hash to a page", () => {
    expect(parseRoute("")).toEqual({ name: "movies" });
    expect(parseRoute("#/")).toEqual({ name: "movies" });
    expect(parseRoute("#/movies")).toEqual({ name: "movies" });
    expect(parseRoute("#/movies/mv-001")).toEqual({ name: "movie", movieId: "mv-001", date: null });
    expect(parseRoute("#/movies/mv-001?date=2026-12-03")).toEqual({ name: "movie", movieId: "mv-001", date: "2026-12-03" });
    expect(parseRoute("#/shows/sh-2026-12-03-h1-1830")).toEqual({ name: "seats", showId: "sh-2026-12-03-h1-1830", seats: [] });
    expect(parseRoute("#/checkout")).toEqual({ name: "checkout" });
    expect(parseRoute("#/bookings")).toEqual({ name: "bookings" });
    expect(parseRoute("#/bookings/b-1")).toEqual({ name: "booking", bookingId: "b-1" });
    expect(parseRoute("#/login")).toEqual({ name: "login", next: null });
    expect(parseRoute("#/register")).toEqual({ name: "register", next: null });
  });

  it("reads picked seats and ignores junk", () => {
    expect(parseRoute("#/shows/s1?seats=C5,C6")).toEqual({ name: "seats", showId: "s1", seats: ["C5", "C6"] });
    expect(parseRoute("#/shows/s1?seats=C5,<x>,Z0")).toEqual({ name: "seats", showId: "s1", seats: ["C5"] });
  });

  it("ignores a bad date", () => {
    expect(parseRoute("#/movies/mv-001?date=tomorrow")).toEqual({ name: "movie", movieId: "mv-001", date: null });
  });

  it("only returns to app routes after login", () => {
    expect(parseRoute(hrefs.login("#/shows/s1?seats=A1,A2"))).toEqual({ name: "login", next: "#/shows/s1?seats=A1,A2" });
    expect(parseRoute("#/login?next=https://evil.example")).toEqual({ name: "login", next: null });
  });

  it("gives notFound for unknown or malformed paths", () => {
    expect(parseRoute("#/nope")).toEqual({ name: "notFound" });
    expect(parseRoute("#/movies/a/b")).toEqual({ name: "notFound" });
    expect(parseRoute("#/movies/%E0%A4%A")).toEqual({ name: "notFound" });
  });

  it("round-trips the hrefs it builds", () => {
    expect(parseRoute(hrefs.seats("s1", ["A1", "B2"]))).toEqual({ name: "seats", showId: "s1", seats: ["A1", "B2"] });
    expect(parseRoute(hrefs.movie("mv-002", "2026-12-04"))).toEqual({ name: "movie", movieId: "mv-002", date: "2026-12-04" });
  });
});

describe("seats", () => {
  it("builds seat ids A1.. from the layout", () => {
    const rows = seatRows({ rows: 3, seatsPerRow: 4 });

    expect(rows).toEqual([
      ["A1", "A2", "A3", "A4"],
      ["B1", "B2", "B3", "B4"],
      ["C1", "C2", "C3", "C4"],
    ]);
    expect(seatRows({ rows: 8, seatsPerRow: 10 }).flat()).toHaveLength(80);
    expect(seatRows({ rows: 8, seatsPerRow: 10 })[7][9]).toBe("H10");
  });

  it("keeps hall order (A2 before A10)", () => {
    expect(["A10", "B1", "A2"].sort(compareSeats)).toEqual(["A2", "A10", "B1"]);
    expect(toggleSeat(["A10"], "A2")).toEqual(["A2", "A10"]);
  });

  it("toggles a seat on and off", () => {
    expect(toggleSeat([], "C5")).toEqual(["C5"]);
    expect(toggleSeat(["C5", "C6"], "C5")).toEqual(["C6"]);
  });

  it("stops at 6 seats and returns the same array", () => {
    const six = ["A1", "A2", "A3", "A4", "A5", "A6"];
    expect(MAX_SEATS).toBe(6);
    expect(toggleSeat(six, "A7")).toBe(six);
    expect(toggleSeat(six, "A1")).toHaveLength(5); // removing still works
  });
});

describe("Dhaka time and BDT", () => {
  it("finds the Dhaka day of an instant (UTC+6)", () => {
    expect(dhakaDate(new Date("2026-12-02T17:59:00Z"))).toBe("2026-12-02");
    expect(dhakaDate(new Date("2026-12-02T18:00:00Z"))).toBe("2026-12-03");
  });

  it("lists today and the next 6 days in Dhaka", () => {
    const days = nextDhakaDays(new Date("2026-12-31T20:00:00Z")); // already 1 Jan in Dhaka
    expect(days).toEqual(["2027-01-01", "2027-01-02", "2027-01-03", "2027-01-04", "2027-01-05", "2027-01-06", "2027-01-07"]);
  });

  it("formats days and times in Dhaka", () => {
    expect(formatDay("2026-12-03")).toBe("Thu 3 Dec");
    expect(formatTime("2026-12-03T12:30:00.000Z")).toBe("18:30");
    expect(formatTime("2026-12-02T18:30:00Z")).toBe("00:30");
    expect(formatDateTime("2026-12-03T12:30:00Z")).toBe("Thu 3 Dec, 18:30");
  });

  it("formats minor units as BDT", () => {
    expect(formatBDT(55000)).toBe("BDT 550.00");
    expect(formatBDT(110000)).toBe("BDT 1,100.00");
    expect(formatBDT(5)).toBe("BDT 0.05");
  });

  it("formats the hold countdown", () => {
    expect(formatCountdown(300_000)).toBe("5:00");
    expect(formatCountdown(65_500)).toBe("1:06");
    expect(formatCountdown(-10)).toBe("0:00");
  });
});

describe("describeError", () => {
  const err = (status: number, code: string) => new ApiError(status, code, "server says no", "req-1");

  it("maps each code to a message and an action", () => {
    expect(describeError(err(409, "SEAT_TAKEN")).action).toBe("refresh-seats");
    expect(describeError(err(409, "HOLD_EXPIRED")).action).toBe("back-to-seats");
    expect(describeError(err(402, "PAYMENT_DECLINED")).action).toBe("try-another-card");
    expect(describeError(err(401, "UNAUTHORIZED")).action).toBe("login");
    expect(describeError(err(503, "DEPENDENCY_UNAVAILABLE")).action).toBe("retry");
    expect(describeError(err(500, "INTERNAL")).action).toBe("retry");
    expect(describeError(err(502, "HTTP_502")).action).toBe("retry");
    expect(describeError(err(0, "NETWORK_ERROR")).action).toBe("retry");
  });

  it("uses clear words and keeps the request id", () => {
    const info = describeError(err(402, "PAYMENT_DECLINED"));
    expect(info.message).toContain("declined");
    expect(info.requestId).toBe("req-1");
    expect(describeError(err(503, "DEPENDENCY_UNAVAILABLE")).message).toContain("try again");
  });

  it("does not treat a failed login as an ended session", () => {
    const info = describeError(err(401, "INVALID_CREDENTIALS"));
    expect(info.action).toBe("none");
    expect(info.message).toBe("Wrong email or password.");
  });

  it("shows the server's text for validation errors", () => {
    expect(describeError(err(400, "VALIDATION_ERROR")).message).toBe("Please check your input: server says no");
  });

  it("handles errors that are not ApiErrors", () => {
    expect(describeError(new Error("boom"))).toMatchObject({ action: "retry", requestId: null });
  });
});

describe("session", () => {
  // A tiny in-memory stand-in for sessionStorage.
  function memoryStorage(): Storage {
    const items = new Map<string, string>();
    return {
      get length() {
        return items.size;
      },
      clear: () => items.clear(),
      getItem: (k) => items.get(k) ?? null,
      key: (i) => [...items.keys()][i] ?? null,
      removeItem: (k) => void items.delete(k),
      setItem: (k, v) => void items.set(k, v),
    };
  }

  it("keeps a valid token and drops an expired one", () => {
    const storage = memoryStorage();
    const now = Date.parse("2026-12-02T10:00:00Z");
    saveSession({ token: "t", expiresAt: "2026-12-02T11:00:00Z" }, storage);

    expect(loadSession(storage, now)?.token).toBe("t");
    expect(loadSession(storage, Date.parse("2026-12-02T11:00:00Z"))).toBeNull();
    expect(storage.length).toBe(0);
  });
});
