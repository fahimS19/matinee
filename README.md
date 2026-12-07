# Matinee

Matinee is a small cinema booking app: you browse movies, pick a show, choose your seats, pay with a test card and get an e-ticket by email.

The app itself is deliberately simple. It exists so there's something real to build a platform around for my BJIT Academy YSD6 DevOps final project: containers, Kubernetes, CI/CD, infrastructure on AWS and monitoring. If you want the bigger picture, these are the docs to read:

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how the pieces fit together
- [docs/adr/](docs/adr/README.md): why things are the way they are (one decision record per file)
- [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md): what's done and what's next
- The documents for the client, in `docs/`: [requirements (BRD)](docs/01-brd.md), [work breakdown](docs/02-wbs.md), [project plan](docs/03-project-plan.md), [technical specification](docs/04-technical-specification.md) with the [architecture diagram](docs/diagrams/architecture-v1.png), and the [Redmine plan](docs/redmine-plan.md)

I use Claude Code as an AI assistant on this project, and I'm open about it. [CLAUDE.md](CLAUDE.md) holds the rules it works under, and [docs/WORKFLOW.md](docs/WORKFLOW.md) describes how I use it. Hours where AI did the work are logged in Redmine.

## Running it on your machine

You need Docker Desktop (with Compose v2), Git for Windows (it ships `openssl`) and about 1 GB of free RAM.

**First time only: create local secrets.** From the repo root, run:

```powershell
.\scripts\new-local-secrets.ps1
```

This generates a JWT key pair in `keys/` and a `.env` file with random passwords. Both are git-ignored, and the script won't overwrite them if they already exist. If you'd rather choose the passwords yourself, copy `.env.example` to `.env` and replace each `change-me`. Use only letters and digits, because the passwords end up inside connection URLs.

**Start everything:**

```powershell
docker compose up -d --build
docker compose ps
```

Give it about a minute. Every service should show `healthy`. Two containers, `catalog-seed` and `rabbitmq-init`, are one-off setup jobs, so `Exited (0)` is what you want to see for them.

**Open it:**

- http://localhost:8000: the app
- http://localhost:8025: Mailpit, where the e-tickets arrive
- http://localhost:15672: the RabbitMQ dashboard (user `matinee`, password is `RABBITMQ_PASSWORD` in your `.env`)

To try a booking, open a movie, pick tomorrow's date and a show, then select some seats. Log in or register, hold the seats and pay with card `4111111111111111`. You'll see a confirmation and the ticket will turn up in Mailpit. If you want to see a failed payment, use `4000000000000002`, which always gets declined. There are more scenarios in [services/frontend/README.md](services/frontend/README.md).

**Generate some traffic** (handy for filling the database or checking that logs and metrics move):

```powershell
docker compose --profile tools run --rm data-generator
```

It makes a batch of bookings and new users, then exits. You can change the amounts with `BOOKINGS`, `NEW_USERS` and `SEED` (see [tools/data-generator/README.md](tools/data-generator/README.md)).

**Look at logs:**

```powershell
docker compose logs -f booking-svc
```

**Stop it:**

```powershell
docker compose down      # stops everything, keeps your data
docker compose down -v   # also wipes the databases
```

## What's inside

There are six services, written in a mix of languages on purpose:

| Service | Language | Does |
|---|---|---|
| frontend | React + Vite | The website, served by nginx |
| user-svc | Go | Registration, login, JWTs |
| catalog-svc | Node.js / TypeScript | Movies, cinemas and shows |
| booking-svc | Go | Seat holds and bookings |
| payment-svc | Python | Fake card payments |
| notification-svc | Python | Sends the e-ticket email |

Behind them are PostgreSQL (users, bookings, payments), MongoDB (the catalog), Redis (temporary seat holds) and RabbitMQ (booking events). A Traefik gateway puts everything under one address (`/api/users`, `/api/catalog`, `/api/booking`), and its routes match the ones used later in Kubernetes. Mailpit stands in for a real mail server.

Only the gateway, Mailpit and the RabbitMQ dashboard are reachable from your machine, and only on `localhost`. The databases and the two Python services stay inside the Docker network.

All of our own containers run as non-root users on a read-only filesystem, with every Linux capability dropped. Image versions are pinned, so builds don't change underneath us. The full list of images is in [docker-compose.yml](docker-compose.yml).

The whole stack uses roughly 530 MiB of RAM when idle (measured with `docker stats` on 2 Dec 2026). MongoDB accounts for about 200 MiB of that, and the Go services only need a few MiB each.

## If something goes wrong

- **You changed a password in `.env` after the first run and now things can't connect.** The databases only create their logins the first time they start on an empty volume. Run `docker compose down -v` and then start again. This deletes your local data.
- **`secret … file not found`.** You skipped the first step. Run `.\scripts\new-local-secrets.ps1`.
- **On Linux, user-svc can't read its key.** openssl creates the private key readable only by you, and the container runs as a different user. Run `chmod 644 keys/jwt-private.pem`. It's a throwaway local key, so this is fine.
