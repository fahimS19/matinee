// What the browser remembers, all in sessionStorage (ADR-041):
// - the login token, gone when the tab closes;
// - the seat hold being paid for, so a reload of #/checkout still works.
// sessionStorage is readable by any script on the page, so an XSS bug could
// steal the token. Accepted for this demo; the real fix is an httpOnly cookie.
import type { LoginResult } from "./types";

export type Session = LoginResult; // { token, expiresAt }

export type PendingHold = {
  holdId: string;
  expiresAt: string;
  showId: string;
  seats: string[];
  movieTitle: string;
  startsAt: string;
  priceCents: number;
};

const SESSION_KEY = "matinee.session";
const HOLD_KEY = "matinee.hold";

export function isExpired(session: Session, now: number): boolean {
  return !(Date.parse(session.expiresAt) > now);
}

// Returns the saved session, or null if there is none or it has expired.
export function loadSession(storage: Storage = sessionStorage, now = Date.now()): Session | null {
  const session = readJson<Session>(storage, SESSION_KEY);
  if (session === null || typeof session.token !== "string" || isExpired(session, now)) {
    storage.removeItem(SESSION_KEY);
    return null;
  }
  return session;
}

export function saveSession(session: Session, storage: Storage = sessionStorage): void {
  storage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function clearSession(storage: Storage = sessionStorage): void {
  storage.removeItem(SESSION_KEY);
  storage.removeItem(HOLD_KEY);
}

export function loadPendingHold(storage: Storage = sessionStorage): PendingHold | null {
  return readJson<PendingHold>(storage, HOLD_KEY);
}

export function savePendingHold(hold: PendingHold, storage: Storage = sessionStorage): void {
  storage.setItem(HOLD_KEY, JSON.stringify(hold));
}

export function clearPendingHold(storage: Storage = sessionStorage): void {
  storage.removeItem(HOLD_KEY);
}

function readJson<T>(storage: Storage, key: string): T | null {
  const text = storage.getItem(key);
  if (text === null) {
    return null;
  }
  try {
    return JSON.parse(text) as T;
  } catch {
    return null;
  }
}
