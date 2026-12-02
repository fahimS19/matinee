import { describe, expect, it } from "vitest";
import { dhakaDayRange } from "../src/dhaka.js";
import type { ShowDoc } from "../src/repository.js";
import { SEED_DAYS, generateCatalog, showsForDay } from "../src/seed-data.js";

describe("generateCatalog", () => {
  it("has 6 movies and 3 halls of 8 × 10 seats with stable ids", () => {
    const { movies, halls } = generateCatalog("2026-12-03");
    expect(movies.map((m) => m._id)).toEqual(["mv-001", "mv-002", "mv-003", "mv-004", "mv-005", "mv-006"]);
    expect(halls.map((h) => h._id)).toEqual(["hall-1", "hall-2", "hall-3"]);
    for (const hall of halls) {
      expect([hall.rows, hall.seatsPerRow]).toEqual([8, 10]);
    }
  });

  it("uses relative poster paths only", () => {
    for (const movie of generateCatalog("2026-12-03").movies) {
      expect(movie.posterUrl).toMatch(/^\/posters\/mv-\d{3}\.jpg$/);
    }
  });

  it("creates 3–4 shows per hall per day for today and the next 7 days", () => {
    const { shows } = generateCatalog("2026-12-03");
    expect(SEED_DAYS).toBe(8);
    for (let d = 3; d <= 10; d++) {
      const day = `2026-12-${String(d).padStart(2, "0")}`;
      const { from, to } = dhakaDayRange(day);
      const ofDay = shows.filter((s) => s.startsAt >= from && s.startsAt < to);
      for (const hallId of ["hall-1", "hall-2", "hall-3"]) {
        const count = ofDay.filter((s) => s.hallId === hallId).length;
        expect(count).toBeGreaterThanOrEqual(3);
        expect(count).toBeLessThanOrEqual(4);
      }
    }
    expect(shows.some((s) => s._id.startsWith("sh-2026-12-11"))).toBe(false);
  });

  it("builds show ids from date, hall and Dhaka start time", () => {
    const show = showsForDay("2026-12-03").find((s) => s._id === "sh-2026-12-03-h2-1830");
    expect(show).toBeDefined();
    expect(show?.hallId).toBe("hall-2");
    expect(show?.startsAt.toISOString()).toBe("2026-12-03T12:30:00.000Z");
    expect(show?.currency).toBe("BDT");
    expect(Number.isInteger(show?.priceCents)).toBe(true);
  });

  it("gives the same documents when run twice", () => {
    expect(generateCatalog("2026-12-03")).toEqual(generateCatalog("2026-12-03"));
  });

  it("gives identical shows for overlapping days when run on the next day", () => {
    const first = generateCatalog("2026-12-03").shows;
    const second = generateCatalog("2026-12-04").shows;

    // Upsert both runs into one "collection" keyed by _id, like MongoDB does.
    const collection = new Map<string, ShowDoc>();
    for (const show of first) collection.set(show._id, show);
    for (const show of second) {
      const existing = collection.get(show._id);
      if (existing) expect(show).toEqual(existing); // same id → same content
      collection.set(show._id, show);
    }

    // 9 distinct days (3–11 Dec) × 11 shows, no duplicates.
    expect(collection.size).toBe(9 * 11);
  });

  it("only references movies and halls that exist", () => {
    const { movies, halls, shows } = generateCatalog("2026-12-03");
    const movieIds = new Set(movies.map((m) => m._id));
    const hallIds = new Set(halls.map((h) => h._id));
    for (const show of shows) {
      expect(movieIds.has(show.movieId)).toBe(true);
      expect(hallIds.has(show.hallId)).toBe(true);
    }
  });
});
