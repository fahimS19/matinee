# frontend

Customer UI: browse movies, pick seats, pay, see bookings. React + Vite + TypeScript, plain `fetch`, no UI library, no router library. In containers it will be served as static files by `nginx-unprivileged` on port 8080, and nginx will answer `/healthz`. That's why there is no health or metrics code here.

## Pages (hash routes)

| Route | Page |
|---|---|
| `#/movies` (also `#/` and empty) | Movie list: poster, title, genre, duration, rating |
| `#/movies/{movieId}?date=YYYY-MM-DD` | Synopsis, day picker (today + next 6 days in Asia/Dhaka), that day's shows. Shows that have started are greyed out |
| `#/shows/{showId}?seats=C5,C6` | Seat map from `layout {rows, seatsPerRow}`; AVAILABLE / HELD / BOOKED / your pick look different; pick 1–6 seats; **Refresh**; **Hold seats**. `seats=` keeps the picks across the login detour |
| `#/checkout` | Held seats, total, countdown to the hold's `expiresAt`, card number, **Pay**, **Cancel** (`DELETE /holds/{id}`) |
| `#/bookings/{bookingId}` | Confirmation |
| `#/bookings` | My bookings, newest first |
| `#/login?next=…`, `#/register?next=…` | Log in / create an account (then logged in straight away), then back to `next` |

`#/checkout`, `#/bookings…` need a login: without one, the login form appears in place and returns to the page afterwards. "Hold seats" without a login goes to `#/login?next=#/shows/{id}?seats=…`, so the user comes back to the same show with the same seats picked. The header shows the name from `GET /api/users/me`, **My bookings** and **Log out**.

Routes are parsed by plain code in `src/route.ts`. Everything after `#` stays in the browser, so the server only ever serves `index.html` and the assets: nginx needs no "SPA fallback".

## How it talks to the backend

All calls go through `src/api.ts` to **relative** paths (`/api/users`, `/api/catalog`, `/api/booking`). Behind the Gateway (DEV and PROD) that is the same origin, so the same build works everywhere with no config and no CORS. Locally, the Vite dev server proxies each prefix to the service's port (below), with no path rewrite, because every service serves its full prefix.

Every call:
- sends `X-Request-ID` (a new UUID). It uses `crypto.randomUUID()`, which browsers only offer on HTTPS or localhost. On plain-HTTP DEV (`http://matinee.local`) it falls back to `crypto.getRandomValues()`;
- adds `Authorization: Bearer <token>` when logged in;
- turns any failure into an `ApiError {status, code, message, requestId}`: the service's `{"error":{"code","message"}}` body, or `HTTP_<status>` for a non-JSON answer (proxy/gateway page), or `NETWORK_ERROR` with status `0` when there was no answer.

Every error box shows a plain message plus **"quote this id: …"** with the request id. The services log that id, so a screenshot leads straight to the log line.

| Error | What the user sees and what happens |
|---|---|
| `SEAT_TAKEN` | "Seats were just taken…": the seat map reloads and picks that are no longer free are dropped. At checkout: link back to the seats |
| `HOLD_EXPIRED` | "Your seat hold has expired…": link back to the seat page with the same seats picked |
| `PAYMENT_DECLINED` | "Your card was declined…": stays on checkout. booking-svc releases the hold on a decline (ARCHITECTURE.md §2.6), so the page **holds the same seats again** (new 5-minute countdown) and the user can try another card. If someone took a seat meanwhile, `SEAT_TAKEN` |
| `401` on a call that sent a token | Token dropped, back to login, then back to the page |
| `INVALID_CREDENTIALS` / `EMAIL_TAKEN` / `VALIDATION_ERROR` | Message on the form |
| `DEPENDENCY_UNAVAILABLE`, any 5xx, network failure | "Something is not working on our side right now. Please try again" + a **Try again** button. After Pay, links to **My bookings** and **Back to seats**: a lost answer may mean the booking went through, and a 503 means the hold was released |

## Login token (ADR-041)

The token and its `expiresAt` from login are kept in **`sessionStorage`**:
- It is gone when the tab closes, and other tabs don't share it.
- At the token's `expiresAt` the app logs out by itself (timer), and an expired token is never loaded on start.
- Risk accepted for this demo: any script running on the page (an XSS bug) can read `sessionStorage` and steal the token. The real fix is an `httpOnly`, `Secure`, `SameSite` cookie set by user-svc, which scripts can't read. That needs backend changes (cookie login, CSRF protection) and is out of scope.

The hold being paid for (`holdId`, `expiresAt`, show, seats, price) is also kept in `sessionStorage`, so reloading `#/checkout` works. Log out clears both.

## Formats

- Times: `Intl.DateTimeFormat` with `timeZone: "Asia/Dhaka"` (e.g. `Thu 3 Dec, 18:30`). The day picker's `YYYY-MM-DD` is the Dhaka calendar day, as catalog-svc expects.
- Money: `priceCents` / `amountCents` are paisa; shown as `BDT 550.00` with `Intl.NumberFormat`. The total on the seat and checkout pages is `priceCents × seats`; the confirmed booking shows booking-svc's own `amountCents`.
- Posters: only same-site paths like `/posters/mv-001.jpg` are used. If the image fails to load (the files don't exist yet), a coloured box with the title is shown instead.

## Environment variables

None. No API base URL is needed: calls are relative (see above).

## Layout

```
index.html                    page shell, <title>Matinee</title>
src/main.tsx                  mounts <App /> and the stylesheet
src/App.tsx                   header, session (login/logout/expiry timer/401), picks the page for the route
src/api.ts                    fetch wrapper (X-Request-ID, Bearer, ApiError) and one function per backend route
src/errors.ts                 error code → message and action
src/route.ts                  hash route parsing and link builders
src/seats.ts                  seat ids from the layout, hall order, 6-seat limit
src/format.ts                 Dhaka dates/times, BDT, countdown
src/session.ts                token and pending hold in sessionStorage
src/useLoad.ts                small hook: load data, keep it while reloading, reload()
src/types.ts                  JSON shapes from ARCHITECTURE.md §2.4
src/components/               MovieList, Poster, SeatGrid, ErrorBox
src/pages/                    Movies, Movie, Seats, Checkout, Booking (confirmation + my bookings), Auth (login + register)
src/styles.css                all styles, mobile first
src/*.test.ts(x), src/components/components.test.tsx   Vitest (node environment)
vite.config.ts                Vite (and Vitest) config; dev-server proxy to the services
```

## Run with the services (PowerShell)

The dev server needs these services running from source, each with its containers, as in the booking-svc README ("Run locally with the other services") and the notification-svc README ("Run with booking-svc"):

| Service | Port | Containers (host port) |
|---|---|---|
| user-svc | 8081 | `matinee-users-pg` (5432) |
| catalog-svc | 8082 | `matinee-catalog-mongo` (27017). Run `npm run build` and `npm run seed` first |
| payment-svc | 8083 | `matinee-payments-pg` (5433) |
| booking-svc | 8084 | `matinee-bookings-pg` (5434), `matinee-redis` (6379), `matinee-rabbitmq` (5672) |
| notification-svc | 8085 | `matinee-mailpit` (SMTP 1025, UI http://localhost:8025) |

The frontend proxies only to user-, catalog- and booking-svc; payment- and notification-svc are needed for paying and for the e-ticket. Then, from `services/frontend`:

```powershell
npm ci
```
```powershell
npm run dev
```
Open http://localhost:5173. Stop with **Ctrl+C**.

### Manual walkthrough

1. **Book.** Movies → a movie → tomorrow → a show → pick 2 seats → **Log in to hold seats** → register or log in → back on the same show with the seats still picked → **Hold seats** → checkout with a 5:00 countdown → card `4111111111111111` → **Pay** → confirmation → **My bookings** (newest first). Mailpit (http://localhost:8025) has the e-ticket.
2. **Booked seats.** Open the same show in a second browser or an incognito window: those seats are grey and can't be clicked (BOOKED).
3. **Declined.** Hold seats, pay with `4000000000000002`: "Your card was declined", still on checkout, "Your seats are held again for 5 minutes", countdown restarted. Pay with another card: confirmed.
4. **Expired hold.** Hold seats and wait until the countdown reaches 0:00 (5 minutes; the message changes). **Pay**: "Your seat hold has expired" + **Pick seats again**, which opens the seat page with the same seats picked.
5. **Dependency down.** Stop catalog-svc (Ctrl+C in its window) and open (or **Refresh**) a seat page: "Something is not working on our side right now. Please try again", with an id to quote. That id is in booking-svc's log (`"request_id":"…"`, `catalog-svc call failed`). Start catalog-svc again → **Try again** works.

Also worth a look: **Cancel** at checkout (back to the seat map, seats free again); **Log out**; a phone-width window (the seat map scrolls sideways if needed).

## Test, lint, build

```powershell
npm test
```
```powershell
npm run lint
```
```powershell
npm run build
```
`lint` runs ESLint, then `tsc` (type check only). `build` type-checks, then writes the static site to `dist/`.

Tests (Vitest, node environment, no DOM library): the api module with a stubbed `fetch` (token header, `X-Request-ID`, error body → `ApiError`, non-JSON error, network failure, 401 handler, UUID fallback); pure helpers (hash routes, seat ids from the layout, hall order, 6-seat limit, Dhaka days/times, BDT, countdown, error code → message, session expiry); `renderToString` of the seat grid, the movie list and the error box.

## Container

`Dockerfile`: `node:24.23.0-alpine3.24` runs `npm ci` and `npm run build`, then `nginxinc/nginx-unprivileged:1.31.7-alpine3.24` with `apk upgrade` at build (ADR-066; uid 101, port 8080) serves `dist/` with `nginx.conf`:
- `GET /healthz` → `200 {"status":"ok"}` (the image's `HEALTHCHECK`);
- one JSON log line per request, with the `X-Request-ID` the app sent;
- `/assets/…` cached for a year (Vite puts a hash in the names); `/posters/…` and `/assets/…` give a plain 404 when missing;
- every other unknown path → `index.html` (SPA fallback for a mistyped or bookmarked path; the app itself only uses hash routes);
- no proxying: `/api/...` is routed by the gateway before nginx.

Runs with a read-only root FS; only `/tmp` is a tmpfs (nginx's pid and temp files). In the compose stack: http://localhost:8000 (README.md "Run locally").

## Later (not in this service yet)

- Poster image files (`/posters/mv-00N.jpg`).
