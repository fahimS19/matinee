# ADR-002 Languages: Go, Node.js (TypeScript), Python

- **Problem:** Handbook requires more than one language.
- **Options:** Java/Spring; Go; Node.js; Python; .NET.
- **Decision:** Go for user-svc and booking-svc; Node.js 24 LTS + TypeScript (Fastify) for catalog-svc; Python 3.14 (FastAPI) for payment-svc and notification-svc; React for the frontend.
- **Why:** Small images and low memory (Go), familiar to the engineer (JS, Python), good client libraries for Postgres, MongoDB, Redis, RabbitMQ in all three. Java was rejected for memory on a 4 GiB node.
- **Consequences:** Three toolchains in CI (lint/test per language). Go is being learned during the project.
