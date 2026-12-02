import { listMovies } from "../api";
import { ErrorBox } from "../components/ErrorBox";
import { MovieList } from "../components/MovieList";
import { useLoad } from "../useLoad";

export function MoviesPage() {
  const movies = useLoad(listMovies, []);

  return (
    <section>
      <h1>Now showing</h1>
      {movies.error !== null && (
        <ErrorBox error={movies.error}>
          <button onClick={movies.reload}>Try again</button>
        </ErrorBox>
      )}
      {movies.loading && movies.data === null && <p>Loading…</p>}
      {movies.data && <MovieList movies={movies.data} />}
    </section>
  );
}
