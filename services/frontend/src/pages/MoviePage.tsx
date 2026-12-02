import { getMovie, listMovieShows } from "../api";
import { ErrorBox } from "../components/ErrorBox";
import { Poster } from "../components/Poster";
import { formatBDT, formatDay, formatTime, nextDhakaDays } from "../format";
import { hrefs } from "../route";
import { useLoad } from "../useLoad";

export function MoviePage({ movieId, date }: { movieId: string; date: string | null }) {
  const days = nextDhakaDays(new Date());
  const day = date !== null && days.includes(date) ? date : days[0];

  const movie = useLoad(() => getMovie(movieId), [movieId]);
  const shows = useLoad(() => listMovieShows(movieId, day), [movieId, day]);

  if (movie.error !== null) {
    return (
      <ErrorBox error={movie.error}>
        <button onClick={movie.reload}>Try again</button>
        <a href={hrefs.movies()}>All movies</a>
      </ErrorBox>
    );
  }
  if (movie.data === null) {
    return <p>Loading…</p>;
  }
  const m = movie.data;

  return (
    <section>
      <div className="movie-head">
        <Poster url={m.posterUrl} title={m.title} />
        <div>
          <h1>{m.title}</h1>
          <p className="muted">
            {m.genre.join(", ")} · {m.durationMin} min · {m.rating}
          </p>
          <p>{m.synopsis}</p>
        </div>
      </div>

      <h2>Pick a day</h2>
      <nav className="days">
        {days.map((d) => (
          <a key={d} href={hrefs.movie(movieId, d)} className={d === day ? "day current" : "day"} aria-current={d === day ? "date" : undefined}>
            {formatDay(d)}
          </a>
        ))}
      </nav>

      <h2>Shows on {formatDay(day)}</h2>
      {shows.error !== null && (
        <ErrorBox error={shows.error}>
          <button onClick={shows.reload}>Try again</button>
        </ErrorBox>
      )}
      {shows.loading && <p>Loading…</p>}
      {!shows.loading && shows.data !== null && shows.data.length === 0 && <p>No shows on this day.</p>}
      {!shows.loading && shows.data !== null && shows.data.length > 0 && (
        <ul className="shows">
          {shows.data.map((show) => {
            const started = Date.parse(show.startsAt) <= Date.now();
            const text = (
              <>
                <strong>{formatTime(show.startsAt)}</strong>
                <span>{show.hallId}</span>
                <span>{formatBDT(show.priceCents)}</span>
              </>
            );
            return (
              <li key={show.id}>
                {started ? (
                  <span className="show started">
                    {text}
                    <em>started</em>
                  </span>
                ) : (
                  <a className="show" href={hrefs.seats(show.id)}>
                    {text}
                  </a>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
