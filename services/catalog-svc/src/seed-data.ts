// Sample catalog data. Pure functions only (no database), so the output can
// be tested. Every id is derived from the data itself, and every show's
// content from its own date, so the same day always gives the same documents
// no matter on which day the seed runs. With upserts by _id, re-running the
// seed never duplicates anything; it only adds the new days.
import { addDays, dhakaTimeToUtc } from "./dhaka.js";
import type { HallDoc, MovieDoc, ShowDoc } from "./repository.js";

export const SEED_DAYS = 8; // today and the next 7 days (Asia/Dhaka)
const CURRENCY = "BDT";
const MATINEE_PRICE_CENTS = 40_000; // BDT 400, shows before 17:00
const EVENING_PRICE_CENTS = 55_000; // BDT 550, shows from 17:00
const DAY_MS = 24 * 60 * 60 * 1000;

// Made-up titles; none of these is a real film.
export const MOVIES: MovieDoc[] = [
  {
    _id: "mv-001",
    title: "The Lantern Keeper",
    genre: ["Drama", "Mystery"],
    durationMin: 118,
    rating: "PG-13",
    posterUrl: "/posters/mv-001.jpg",
    synopsis: "A lighthouse keeper on a river island finds letters that predict the next storm.",
  },
  {
    _id: "mv-002",
    title: "Monsoon Express",
    genre: ["Action", "Thriller"],
    durationMin: 126,
    rating: "PG-13",
    posterUrl: "/posters/mv-002.jpg",
    synopsis: "A night train, a stolen ledger and four strangers who all want it.",
  },
  {
    _id: "mv-003",
    title: "Paper Kites",
    genre: ["Family", "Comedy"],
    durationMin: 97,
    rating: "G",
    posterUrl: "/posters/mv-003.jpg",
    synopsis: "Two siblings enter a kite contest with a kite that will not stay on the ground.",
  },
  {
    _id: "mv-004",
    title: "Orbit of Small Things",
    genre: ["Sci-Fi", "Drama"],
    durationMin: 134,
    rating: "PG",
    posterUrl: "/posters/mv-004.jpg",
    synopsis: "A repair technician on a cargo station keeps a forgotten satellite alive.",
  },
  {
    _id: "mv-005",
    title: "The Quiet Market",
    genre: ["Crime"],
    durationMin: 109,
    rating: "R",
    posterUrl: "/posters/mv-005.jpg",
    synopsis: "A spice trader becomes the only witness to a deal no one admits happened.",
  },
  {
    _id: "mv-006",
    title: "Saltwater Songs",
    genre: ["Romance", "Music"],
    durationMin: 112,
    rating: "PG",
    posterUrl: "/posters/mv-006.jpg",
    synopsis: "A ferry musician and a sound engineer record a coastline before it changes.",
  },
];

// Three halls of 8 rows (A–H) × 10 seats: seat ids A1 … H10.
export const HALLS: HallDoc[] = [1, 2, 3].map((n) => ({
  _id: `hall-${n}`,
  name: `Hall ${n}`,
  rows: 8,
  seatsPerRow: 10,
}));

// Start times (Asia/Dhaka) per hall, 3–4 a day.
const SLOTS: Record<string, string[]> = {
  "hall-1": ["10:00", "13:30", "17:00", "20:30"],
  "hall-2": ["11:00", "14:30", "18:30"],
  "hall-3": ["12:30", "16:00", "19:30", "23:00"],
};

// showsForDay returns the shows of one Dhaka calendar day.
export function showsForDay(day: string): ShowDoc[] {
  // Days since 1970-01-01: rotates which movie plays when, from the date alone.
  const dayNumber = Date.parse(`${day}T00:00:00Z`) / DAY_MS;
  const shows: ShowDoc[] = [];

  HALLS.forEach((hall, hallIndex) => {
    SLOTS[hall._id].forEach((time, slotIndex) => {
      const movie = MOVIES[(dayNumber + hallIndex * 2 + slotIndex) % MOVIES.length];
      const hallNumber = hall._id.replace("hall-", "");
      shows.push({
        _id: `sh-${day}-h${hallNumber}-${time.replace(":", "")}`,
        movieId: movie._id,
        hallId: hall._id,
        startsAt: dhakaTimeToUtc(day, time),
        priceCents: time < "17:00" ? MATINEE_PRICE_CENTS : EVENING_PRICE_CENTS,
        currency: CURRENCY,
      });
    });
  });
  return shows;
}

// generateCatalog returns all documents to upsert for `days` days from firstDay.
export function generateCatalog(firstDay: string, days: number = SEED_DAYS) {
  const shows: ShowDoc[] = [];
  for (let i = 0; i < days; i++) {
    shows.push(...showsForDay(addDays(firstDay, i)));
  }
  return { movies: MOVIES, halls: HALLS, shows };
}
