import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ApiError } from "../api";
import type { Movie } from "../types";
import { ErrorBox } from "./ErrorBox";
import { MovieList } from "./MovieList";
import { posterColour } from "./Poster";
import { SeatGrid } from "./SeatGrid";

describe("SeatGrid", () => {
  const html = renderToString(
    <SeatGrid
      layout={{ rows: 2, seatsPerRow: 3 }}
      states={{ A1: "AVAILABLE", A2: "HELD", A3: "BOOKED", B1: "AVAILABLE", B2: "AVAILABLE", B3: "AVAILABLE" }}
      selected={["B2"]}
      onToggle={() => {}}
    />,
  );
  // The <button> tag of one seat.
  const seat = (id: string) => html.match(new RegExp(`<button[^>]*data-seat="${id}"[^>]*>`))?.[0] ?? "";

  it("draws one button per seat of the layout", () => {
    expect(html.match(/data-seat="/g)).toHaveLength(6);
    expect(seat("A1")).not.toBe("");
    expect(seat("B3")).not.toBe("");
  });

  it("gives each state its own look and only lets free seats be clicked", () => {
    expect(seat("A1")).toContain("seat-available");
    expect(seat("A1")).not.toContain("disabled");
    expect(seat("A2")).toContain("seat-held");
    expect(seat("A2")).toContain("disabled");
    expect(seat("A3")).toContain("seat-booked");
    expect(seat("A3")).toContain("disabled");
    expect(seat("B2")).toContain("seat-selected");
    expect(seat("B2")).toContain('aria-pressed="true"');
  });

  it("labels the rows", () => {
    expect(html).toContain('class="row-label">A<');
    expect(html).toContain('class="row-label">B<');
  });
});

describe("MovieList", () => {
  const movies: Movie[] = [
    { id: "mv-001", title: "The Quiet Market", genre: ["Drama", "Mystery"], durationMin: 112, rating: "PG-13", posterUrl: "/posters/mv-001.jpg" },
    { id: "mv-002", title: "Outside Link", genre: ["Action"], durationMin: 95, rating: "G", posterUrl: "https://example.com/x.jpg" },
  ];
  const html = renderToString(<MovieList movies={movies} />);

  it("shows title, genre, duration and rating, linking to the movie", () => {
    expect(html).toContain("The Quiet Market");
    expect(html).toContain("Drama, Mystery");
    expect(html).toContain("112<!-- --> min · <!-- -->PG-13");
    expect(html).toContain('href="#/movies/mv-001"');
  });

  it("uses same-site poster paths and a coloured box for anything else", () => {
    expect(html).toContain('src="/posters/mv-001.jpg"');
    expect(html).not.toContain("example.com");
    expect(html).toContain("poster-fallback");
  });

  it("says so when there are no movies", () => {
    expect(renderToString(<MovieList movies={[]} />)).toContain("No movies");
  });
});

describe("posterColour", () => {
  it("gives the same title the same colour", () => {
    expect(posterColour("The Quiet Market")).toBe(posterColour("The Quiet Market"));
    expect(posterColour("The Quiet Market")).toMatch(/^hsl\(\d+ 45% 32%\)$/);
  });
});

describe("ErrorBox", () => {
  it("shows the message and the request id to quote", () => {
    const html = renderToString(<ErrorBox error={new ApiError(503, "DEPENDENCY_UNAVAILABLE", "catalog down", "req-42")} />);

    expect(html).toContain("try again");
    expect(html).toContain("quote this id");
    expect(html).toContain("req-42");
  });
});
