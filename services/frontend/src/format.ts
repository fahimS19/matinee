// Dates in Asia/Dhaka and money in BDT, with the built-in Intl API only.
// Bangladesh has no daylight saving time, so a day is always exactly 24 h.
const ZONE = "Asia/Dhaka";
const DAY_MS = 24 * 60 * 60 * 1000;

const dayParts = new Intl.DateTimeFormat("en-GB", {
  timeZone: ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});
const dayLabel = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, weekday: "short", day: "numeric", month: "short" });
const timeOnly = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "BDT", currencyDisplay: "code" });

// The Dhaka calendar day of an instant, as YYYY-MM-DD (the catalog's `date`).
export function dhakaDate(instant: Date): string {
  const parts = dayParts.formatToParts(instant);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}`;
}

// Today in Dhaka plus the following days: ["2026-12-02", …] (7 by default).
export function nextDhakaDays(now: Date, count = 7): string[] {
  const days: string[] = [];
  for (let i = 0; i < count; i++) {
    days.push(dhakaDate(new Date(now.getTime() + i * DAY_MS)));
  }
  return days;
}

// "2026-12-03" → "Thu 3 Dec" (noon Dhaka time, so the day can't shift).
export function formatDay(date: string): string {
  return dayLabel.format(new Date(`${date}T12:00:00+06:00`));
}

// ISO time → "18:30" in Dhaka.
export function formatTime(iso: string): string {
  return timeOnly.format(new Date(iso));
}

// ISO time → "Thu 3 Dec, 18:30" in Dhaka.
export function formatDateTime(iso: string): string {
  const instant = new Date(iso);
  return `${dayLabel.format(instant)}, ${timeOnly.format(instant)}`;
}

// 55000 → "BDT 550.00". Amounts are integer minor units (paisa).
// Intl puts a no-break space after the code; a normal space reads the same
// and keeps the text simple to copy and test.
export function formatBDT(cents: number): string {
  return money.format(cents / 100).replace(/\u00a0/g, " ");
}

// Milliseconds left → "4:05"; never negative.
export function formatCountdown(msLeft: number): string {
  const total = Math.max(0, Math.ceil(msLeft / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}
