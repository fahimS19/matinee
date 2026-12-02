// Calendar days in Asia/Dhaka. Bangladesh has used a fixed UTC+06:00 with no
// daylight saving since 2009, so plain arithmetic is exact and no time-zone
// library is needed.

const DHAKA_OFFSET_MS = 6 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

// dhakaTimeToUtc converts a Dhaka wall-clock time ("HH:MM") on day
// "YYYY-MM-DD" to the UTC instant.
export function dhakaTimeToUtc(day: string, time: string): Date {
  return new Date(Date.parse(`${day}T${time}:00Z`) - DHAKA_OFFSET_MS);
}

// dhakaDayRange returns the half-open UTC range [from, to) that covers the
// Dhaka calendar day. "2026-12-03" → 2026-12-02T18:00Z up to 2026-12-03T18:00Z.
export function dhakaDayRange(day: string): { from: Date; to: Date } {
  const from = dhakaTimeToUtc(day, "00:00");
  return { from, to: new Date(from.getTime() + DAY_MS) };
}

// dhakaToday returns the current Dhaka calendar day as "YYYY-MM-DD".
export function dhakaToday(now: Date): string {
  return new Date(now.getTime() + DHAKA_OFFSET_MS).toISOString().slice(0, 10);
}

// addDays returns the calendar day n days after day (n may be negative).
export function addDays(day: string, n: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);
}
