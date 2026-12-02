// Database access for the catalog (MongoDB database "catalog",
// ARCHITECTURE.md §2.5). Routes only see the CatalogRepository interface, so
// tests can use an in-memory fake instead of MongoDB.
import type { Db } from "mongodb";

export type MovieDoc = {
  _id: string; // stable seed id, e.g. "mv-001"
  title: string;
  genre: string[];
  durationMin: number;
  rating: string;
  posterUrl: string;
  synopsis: string;
};

export type HallDoc = {
  _id: string; // e.g. "hall-1"
  name: string;
  rows: number;
  seatsPerRow: number;
};

export type ShowDoc = {
  _id: string; // e.g. "sh-2026-12-03-h1-1830"
  movieId: string;
  hallId: string;
  startsAt: Date; // stored as a BSON date (UTC)
  priceCents: number;
  currency: string;
};

export type ShowFilter = { from: Date; to: Date; movieId?: string };

export interface CatalogRepository {
  listMovies(): Promise<MovieDoc[]>;
  getMovie(id: string): Promise<MovieDoc | null>;
  getMoviesByIds(ids: string[]): Promise<MovieDoc[]>;
  getHallsByIds(ids: string[]): Promise<HallDoc[]>;
  getShow(id: string): Promise<ShowDoc | null>;
  // Shows with from <= startsAt < to, sorted by startsAt.
  findShows(filter: ShowFilter): Promise<ShowDoc[]>;
  // Throws when MongoDB does not answer (used by /readyz).
  ping(): Promise<void>;
}

// ensureIndexes creates the indexes the show queries need. createIndexes does
// nothing when an index with the same keys and options already exists, so it
// is safe on every startup and from several replicas at once.
export async function ensureIndexes(db: Db): Promise<void> {
  await db.collection<ShowDoc>("shows").createIndexes([
    { key: { startsAt: 1 } }, // GET /shows?date=
    { key: { movieId: 1, startsAt: 1 } }, // GET /movies/{id}/shows?date=
  ]);
}

export class MongoCatalogRepository implements CatalogRepository {
  constructor(private readonly db: Db) {}

  private get movies() {
    return this.db.collection<MovieDoc>("movies");
  }
  private get halls() {
    return this.db.collection<HallDoc>("halls");
  }
  private get shows() {
    return this.db.collection<ShowDoc>("shows");
  }

  listMovies(): Promise<MovieDoc[]> {
    return this.movies.find().sort({ _id: 1 }).toArray();
  }

  getMovie(id: string): Promise<MovieDoc | null> {
    return this.movies.findOne({ _id: id });
  }

  getMoviesByIds(ids: string[]): Promise<MovieDoc[]> {
    return this.movies.find({ _id: { $in: ids } }).toArray();
  }

  getHallsByIds(ids: string[]): Promise<HallDoc[]> {
    return this.halls.find({ _id: { $in: ids } }).toArray();
  }

  getShow(id: string): Promise<ShowDoc | null> {
    return this.shows.findOne({ _id: id });
  }

  findShows({ from, to, movieId }: ShowFilter): Promise<ShowDoc[]> {
    const query = movieId === undefined
      ? { startsAt: { $gte: from, $lt: to } }
      : { movieId, startsAt: { $gte: from, $lt: to } };
    return this.shows.find(query).sort({ startsAt: 1 }).toArray();
  }

  async ping(): Promise<void> {
    await this.db.command({ ping: 1 });
  }
}
