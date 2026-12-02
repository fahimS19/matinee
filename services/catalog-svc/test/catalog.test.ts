import type { FastifyInstance } from "fastify";
import { afterEach, describe, expect, it } from "vitest";
import { buildApp } from "../src/app.js";
import { generateCatalog } from "../src/seed-data.js";
import type { ShowDoc } from "../src/repository.js";
import { FakeRepository } from "./fake-repository.js";

// Seed data for 3 and 4 Dec 2026, plus one late-night show at 00:30 Dhaka
// time on 3 Dec (= 2 Dec 18:30 UTC), which must count as a 3 Dec show.
const midnightShow: ShowDoc = {
  _id: "sh-2026-12-03-h1-0030",
  movieId: "mv-001",
  hallId: "hall-1",
  startsAt: new Date("2026-12-02T18:30:00Z"),
  priceCents: 55_000,
  currency: "BDT",
};

let app: FastifyInstance;

function setup(repo?: FakeRepository) {
  const { movies, halls, shows } = generateCatalog("2026-12-03", 2);
  const fake = repo ?? new FakeRepository(movies, halls, [...shows, midnightShow]);
  app = buildApp({ logLevel: "silent", repo: fake });
  return fake;
}

async function get(url: string) {
  const res = await app.inject({ method: "GET", url });
  return { status: res.statusCode, body: res.json() };
}

afterEach(async () => {
  await app.close();
});

describe("GET /api/catalog/movies", () => {
  it("lists all movies with the summary fields and id instead of _id", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies");
    expect(status).toBe(200);
    expect(body).toHaveLength(6);
    expect(body[0]).toEqual({
      id: "mv-001",
      title: "The Lantern Keeper",
      genre: ["Drama", "Mystery"],
      durationMin: 118,
      rating: "PG-13",
      posterUrl: "/posters/mv-001.jpg",
    });
  });
});

describe("GET /api/catalog/movies/:movieId", () => {
  it("returns the movie with its synopsis", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies/mv-002");
    expect(status).toBe(200);
    expect(body.id).toBe("mv-002");
    expect(body.synopsis).toBeTypeOf("string");
    expect(body).not.toHaveProperty("_id");
  });

  it("returns 404 NOT_FOUND for an unknown movie", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies/mv-999");
    expect(status).toBe(404);
    expect(body).toEqual({ error: { code: "NOT_FOUND", message: "movie not found" } });
  });
});

describe("GET /api/catalog/movies/:movieId/shows", () => {
  it("returns the movie's shows of that Dhaka day, sorted by startsAt", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies/mv-001/shows?date=2026-12-03");
    expect(status).toBe(200);
    expect(body.length).toBeGreaterThan(1);
    expect(body.every((s: { movieId: string }) => s.movieId === "mv-001")).toBe(true);
    expect(body[0].id).toBe("sh-2026-12-03-h1-0030"); // the 00:30 show comes first
    const times = body.map((s: { startsAt: string }) => s.startsAt);
    expect(times).toEqual([...times].sort());
  });

  it("returns an empty list for a day without shows", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies/mv-001/shows?date=2027-01-15");
    expect(status).toBe(200);
    expect(body).toEqual([]);
  });

  it("returns 404 NOT_FOUND for an unknown movie", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies/mv-999/shows?date=2026-12-03");
    expect(status).toBe(404);
    expect(body.error.code).toBe("NOT_FOUND");
  });

  it.each(["2026-13-40", "03-12-2026", "2026-02-30", "today"])("returns 400 for bad date %s", async (date) => {
    setup();
    const { status, body } = await get(`/api/catalog/movies/mv-001/shows?date=${date}`);
    expect(status).toBe(400);
    expect(body.error.code).toBe("VALIDATION_ERROR");
    expect(body.error.message).toBeTypeOf("string");
  });

  it("returns 400 when date is missing", async () => {
    setup();
    const { status, body } = await get("/api/catalog/movies/mv-001/shows");
    expect(status).toBe(400);
    expect(body.error.code).toBe("VALIDATION_ERROR");
  });
});

describe("GET /api/catalog/shows/:showId", () => {
  it("returns the show with movieTitle, layout and capacity", async () => {
    setup();
    const { status, body } = await get("/api/catalog/shows/sh-2026-12-03-h1-0030");
    expect(status).toBe(200);
    expect(body).toEqual({
      id: "sh-2026-12-03-h1-0030",
      movieId: "mv-001",
      movieTitle: "The Lantern Keeper",
      hallId: "hall-1",
      startsAt: "2026-12-02T18:30:00.000Z",
      priceCents: 55_000,
      currency: "BDT",
      layout: { rows: 8, seatsPerRow: 10 },
      capacity: 80,
    });
  });

  it("returns 404 NOT_FOUND for an unknown show", async () => {
    setup();
    const { status, body } = await get("/api/catalog/shows/sh-nope");
    expect(status).toBe(404);
    expect(body).toEqual({ error: { code: "NOT_FOUND", message: "show not found" } });
  });
});

describe("GET /api/catalog/shows", () => {
  it("returns every show of that Dhaka day, sorted by startsAt", async () => {
    setup();
    const { status, body } = await get("/api/catalog/shows?date=2026-12-03");
    expect(status).toBe(200);
    expect(body).toHaveLength(11 + 1); // 4 + 3 + 4 seeded slots + the 00:30 show
    expect(body[0].id).toBe("sh-2026-12-03-h1-0030");
    expect(body.at(-1).id).toBe("sh-2026-12-03-h3-2300");
    expect(body.every((s: { capacity: number }) => s.capacity === 80)).toBe(true);
    const times = body.map((s: { startsAt: string }) => s.startsAt);
    expect(times).toEqual([...times].sort());
  });

  it("does not include the 00:30 show on the previous day", async () => {
    setup();
    const { body } = await get("/api/catalog/shows?date=2026-12-02");
    expect(body).toEqual([]);
  });

  it("returns 400 for a bad date", async () => {
    setup();
    const { status, body } = await get("/api/catalog/shows?date=2026-12-32");
    expect(status).toBe(400);
    expect(body.error.code).toBe("VALIDATION_ERROR");
  });

  it("returns 400 when date is missing", async () => {
    setup();
    const { status, body } = await get("/api/catalog/shows");
    expect(status).toBe(400);
    expect(body.error.code).toBe("VALIDATION_ERROR");
  });
});

describe("errors", () => {
  it("returns 404 NOT_FOUND for an unknown route", async () => {
    setup();
    const { status, body } = await get("/api/catalog/nothing-here");
    expect(status).toBe(404);
    expect(body.error.code).toBe("NOT_FOUND");
  });

  it("returns 500 INTERNAL when the database fails", async () => {
    const repo = new FakeRepository();
    repo.failWith = new Error("connection lost");
    setup(repo);
    const { status, body } = await get("/api/catalog/movies");
    expect(status).toBe(500);
    expect(body).toEqual({ error: { code: "INTERNAL", message: "something went wrong" } });
  });
});
