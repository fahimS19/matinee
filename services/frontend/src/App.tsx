import { useCallback, useEffect, useState } from "react";
import { getMe, setUnauthorizedHandler } from "./api";
import { CheckoutPage } from "./pages/CheckoutPage";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { BookingsPage, ConfirmationPage } from "./pages/BookingPages";
import { MoviePage } from "./pages/MoviePage";
import { MoviesPage } from "./pages/MoviesPage";
import { SeatsPage } from "./pages/SeatsPage";
import { hrefs, navigate, parseRoute, type Route } from "./route";
import { clearSession, loadSession, saveSession, type Session } from "./session";
import type { Me } from "./types";

// Where to come back to after logging in: the current page, unless that is
// the login or register page itself.
function returnHash(): string | null {
  const route = parseRoute(window.location.hash);
  return route.name === "login" || route.name === "register" ? null : window.location.hash || null;
}

export function App() {
  const [hash, setHash] = useState(window.location.hash);
  const [session, setSession] = useState<Session | null>(() => loadSession());
  const [me, setMe] = useState<Me | null>(null);

  useEffect(() => {
    const onChange = () => {
      setHash(window.location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setSession(null);
    setMe(null);
  }, []);

  // A 401 on a call that sent the token, or the token's expiry time: the
  // session is over. Log out and go to login, coming back here afterwards.
  const sessionEnded = useCallback(() => {
    logout();
    navigate(hrefs.login(returnHash()));
  }, [logout]);

  useEffect(() => setUnauthorizedHandler(sessionEnded), [sessionEnded]);

  useEffect(() => {
    if (session === null) {
      return;
    }
    const timer = setTimeout(sessionEnded, Math.max(0, Date.parse(session.expiresAt) - Date.now()));
    return () => clearTimeout(timer);
  }, [session, sessionEnded]);

  // The name in the header.
  useEffect(() => {
    if (session === null) {
      return;
    }
    let current = true;
    getMe(session.token).then(
      (user) => current && setMe(user),
      () => {}, // a 401 is handled by sessionEnded; otherwise the header just shows no name
    );
    return () => {
      current = false;
    };
  }, [session]);

  function onLogin(newSession: Session, next: string | null) {
    saveSession(newSession);
    setSession(newSession);
    navigate(next ?? hrefs.movies());
  }

  const route = parseRoute(hash);

  return (
    <>
      <header className="top">
        <a className="brand" href={hrefs.movies()}>
          Matinee
        </a>
        <nav>
          {session !== null ? (
            <>
              <a href={hrefs.bookings()}>My bookings</a>
              <span className="user">{me?.name ?? ""}</span>
              <button
                className="link"
                onClick={() => {
                  logout();
                  navigate(hrefs.movies());
                }}
              >
                Log out
              </button>
            </>
          ) : (
            <a href={hrefs.login(returnHash())}>Log in</a>
          )}
        </nav>
      </header>
      <main>{page(route, session, onLogin)}</main>
    </>
  );
}

function page(route: Route, session: Session | null, onLogin: (s: Session, next: string | null) => void) {
  // Pages that need a login show the login form in place, then come back.
  const needsLogin = route.name === "checkout" || route.name === "booking" || route.name === "bookings";
  if (needsLogin && session === null) {
    return <LoginPage next={window.location.hash} onLogin={onLogin} />;
  }

  switch (route.name) {
    case "movies":
      return <MoviesPage />;
    case "movie":
      return <MoviePage movieId={route.movieId} date={route.date} />;
    case "seats":
      // key: a different show starts with a fresh page (fresh picks)
      return <SeatsPage key={route.showId} showId={route.showId} initialSeats={route.seats} session={session} />;
    case "checkout":
      return <CheckoutPage session={session!} />;
    case "booking":
      return <ConfirmationPage bookingId={route.bookingId} session={session!} />;
    case "bookings":
      return <BookingsPage session={session!} />;
    case "login":
      return <LoginPage next={route.next} onLogin={onLogin} />;
    case "register":
      return <RegisterPage next={route.next} onLogin={onLogin} />;
    case "notFound":
      return (
        <p>
          Page not found. <a href={hrefs.movies()}>Back to movies</a>
        </p>
      );
  }
}
