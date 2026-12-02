// The public catalog API (ARCHITECTURE.md §2.4). All routes are public: no JWT.
import type { FastifyInstance, FastifyReply } from "fastify";
import { dhakaDayRange } from "./dhaka.js";
import type { CatalogRepository, HallDoc, MovieDoc, ShowDoc } from "./repository.js";

// JSON schemas: Fastify validates params and query strings before the handler
// runs; a failure becomes 400 VALIDATION_ERROR in app.ts's error handler.
// format "date" (from ajv-formats, bundled with Fastify) accepts only real
// calendar days in the form YYYY-MM-DD, so "2026-02-30" is rejected too.
const dateQuery = {
  type: "object",
  properties: { date: { type: "string", format: "date" } },
  required: ["date"],
} as const;

const idParam = (name: string) =>
  ({
    type: "object",
    properties: { [name]: { type: "string", minLength: 1, maxLength: 100 } },
    required: [name],
  }) as const;

type MovieParams = { movieId: string };
type ShowParams = { showId: string };
type DateQuery = { date: string };

function movieSummary(m: MovieDoc) {
  return {
    id: m._id,
    title: m.title,
    genre: m.genre,
    durationMin: m.durationMin,
    rating: m.rating,
    posterUrl: m.posterUrl,
  };
}

// toShowView is the show as the API returns it: the show joined with its
// movie title and its hall's seat layout. booking-svc builds the seat map
// from layout and the data export uses capacity.
export function toShowView(show: ShowDoc, movie: MovieDoc, hall: HallDoc) {
  return {
    id: show._id,
    movieId: show.movieId,
    movieTitle: movie.title,
    hallId: show.hallId,
    startsAt: show.startsAt.toISOString(),
    priceCents: show.priceCents,
    currency: show.currency,
    layout: { rows: hall.rows, seatsPerRow: hall.seatsPerRow },
    capacity: hall.rows * hall.seatsPerRow,
  };
}

function notFound(reply: FastifyReply, message: string) {
  return reply.code(404).send({ error: { code: "NOT_FOUND", message } });
}

export function registerCatalogRoutes(app: FastifyInstance, repo: CatalogRepository): void {
  // showViews joins a list of shows with their movies and halls using two
  // extra queries (not one query per show).
  async function showViews(shows: ShowDoc[]) {
    const movieIds = [...new Set(shows.map((s) => s.movieId))];
    const hallIds = [...new Set(shows.map((s) => s.hallId))];
    const movies = new Map((await repo.getMoviesByIds(movieIds)).map((m) => [m._id, m]));
    const halls = new Map((await repo.getHallsByIds(hallIds)).map((h) => [h._id, h]));

    return shows.map((show) => {
      const movie = movies.get(show.movieId);
      const hall = halls.get(show.hallId);
      if (!movie || !hall) {
        // Only possible if the seed data is broken; becomes a logged 500.
        throw new Error(`show ${show._id} references a missing movie or hall`);
      }
      return toShowView(show, movie, hall);
    });
  }

  app.get("/api/catalog/movies", async () => {
    const movies = await repo.listMovies();
    return movies.map(movieSummary);
  });

  app.get<{ Params: MovieParams }>(
    "/api/catalog/movies/:movieId",
    { schema: { params: idParam("movieId") } },
    async (request, reply) => {
      const movie = await repo.getMovie(request.params.movieId);
      if (!movie) return notFound(reply, "movie not found");
      return { ...movieSummary(movie), synopsis: movie.synopsis };
    },
  );

  app.get<{ Params: MovieParams; Querystring: DateQuery }>(
    "/api/catalog/movies/:movieId/shows",
    { schema: { params: idParam("movieId"), querystring: dateQuery } },
    async (request, reply) => {
      const { movieId } = request.params;
      const movie = await repo.getMovie(movieId);
      if (!movie) return notFound(reply, "movie not found");
      const shows = await repo.findShows({ ...dhakaDayRange(request.query.date), movieId });
      return showViews(shows);
    },
  );

  app.get<{ Params: ShowParams }>(
    "/api/catalog/shows/:showId",
    { schema: { params: idParam("showId") } },
    async (request, reply) => {
      const show = await repo.getShow(request.params.showId);
      if (!show) return notFound(reply, "show not found");
      const [view] = await showViews([show]);
      return view;
    },
  );

  app.get<{ Querystring: DateQuery }>(
    "/api/catalog/shows",
    { schema: { querystring: dateQuery } },
    async (request) => {
      const shows = await repo.findShows(dhakaDayRange(request.query.date));
      return showViews(shows);
    },
  );
}
