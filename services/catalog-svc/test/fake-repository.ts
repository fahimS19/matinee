// In-memory CatalogRepository for tests: same behaviour as the MongoDB one,
// no database needed.
import type { CatalogRepository, HallDoc, MovieDoc, ShowDoc, ShowFilter } from "../src/repository.js";

export class FakeRepository implements CatalogRepository {
  pingError: Error | null = null; // set to make /readyz fail
  failWith: Error | null = null; // set to make every query fail

  constructor(
    public movies: MovieDoc[] = [],
    public halls: HallDoc[] = [],
    public shows: ShowDoc[] = [],
  ) {}

  private check(): void {
    if (this.failWith) throw this.failWith;
  }

  async listMovies() {
    this.check();
    return [...this.movies].sort((a, b) => a._id.localeCompare(b._id));
  }
  async getMovie(id: string) {
    this.check();
    return this.movies.find((m) => m._id === id) ?? null;
  }
  async getMoviesByIds(ids: string[]) {
    this.check();
    return this.movies.filter((m) => ids.includes(m._id));
  }
  async getHallsByIds(ids: string[]) {
    this.check();
    return this.halls.filter((h) => ids.includes(h._id));
  }
  async getShow(id: string) {
    this.check();
    return this.shows.find((s) => s._id === id) ?? null;
  }
  async findShows({ from, to, movieId }: ShowFilter) {
    this.check();
    return this.shows
      .filter((s) => s.startsAt >= from && s.startsAt < to)
      .filter((s) => movieId === undefined || s.movieId === movieId)
      .sort((a, b) => a.startsAt.getTime() - b.startsAt.getTime());
  }
  async ping() {
    if (this.pingError) throw this.pingError;
  }
}
