import { describe, expect, it } from "vitest";
import { addDays, dhakaDayRange, dhakaTimeToUtc, dhakaToday } from "../src/dhaka.js";

function inRange(instant: Date, range: { from: Date; to: Date }): boolean {
  return instant >= range.from && instant < range.to;
}

describe("dhakaDayRange", () => {
  it("covers 18:00 UTC of the previous day up to 18:00 UTC", () => {
    expect(dhakaDayRange("2026-12-03")).toEqual({
      from: new Date("2026-12-02T18:00:00Z"),
      to: new Date("2026-12-03T18:00:00Z"),
    });
  });

  it("puts a show at 00:30 Dhaka time on the Dhaka day, not the UTC day", () => {
    const show = dhakaTimeToUtc("2026-12-03", "00:30");
    expect(show.toISOString()).toBe("2026-12-02T18:30:00.000Z");
    expect(inRange(show, dhakaDayRange("2026-12-03"))).toBe(true);
    expect(inRange(show, dhakaDayRange("2026-12-02"))).toBe(false);
  });

  it("keeps 23:59 on the same day and 00:00 on the next", () => {
    expect(inRange(dhakaTimeToUtc("2026-12-03", "23:59"), dhakaDayRange("2026-12-03"))).toBe(true);
    expect(inRange(dhakaTimeToUtc("2026-12-04", "00:00"), dhakaDayRange("2026-12-03"))).toBe(false);
  });
});

describe("dhakaToday", () => {
  it("switches to the next day at 18:00 UTC", () => {
    expect(dhakaToday(new Date("2026-12-02T17:59:59Z"))).toBe("2026-12-02");
    expect(dhakaToday(new Date("2026-12-02T18:00:00Z"))).toBe("2026-12-03");
  });
});

describe("addDays", () => {
  it("crosses month and year ends", () => {
    expect(addDays("2026-11-30", 1)).toBe("2026-12-01");
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2026-12-01", -1)).toBe("2026-11-30");
  });
});
