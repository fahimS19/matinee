import { hrefs } from "../route";
import type { Movie } from "../types";
import { Poster } from "./Poster";

export function MovieList({ movies }: { movies: Movie[] }) {
  if (movies.length === 0) {
    return <p>No movies are showing right now.</p>;
  }
  return (
    <ul className="movie-list">
      {movies.map((movie) => (
        <li key={movie.id}>
          <a className="movie-card" href={hrefs.movie(movie.id)}>
            <Poster url={movie.posterUrl} title={movie.title} />
            <strong>{movie.title}</strong>
            <span className="muted">{movie.genre.join(", ")}</span>
            <span className="muted">
              {movie.durationMin} min · {movie.rating}
            </span>
          </a>
        </li>
      ))}
    </ul>
  );
}
