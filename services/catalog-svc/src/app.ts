import { randomUUID } from "node:crypto";
import Fastify, { LogController, type FastifyInstance } from "fastify";
import { createMetrics } from "./metrics.js";
import type { CatalogRepository } from "./repository.js";
import { registerCatalogRoutes } from "./routes.js";

export const SERVICE_NAME = "catalog-svc";
const REQUEST_ID_HEADER = "x-request-id";
const READY_TIMEOUT_MS = 2_000;

// buildApp creates the Fastify app without starting it, so tests can call it
// with app.inject() and no network port.
export function buildApp(options: { logLevel?: string; repo: CatalogRepository }): FastifyInstance {
  const metrics = createMetrics();

  const app = Fastify({
    logger: {
      level: options.logLevel ?? "info",
      base: { service: SERVICE_NAME }, // replaces pino's default pid/hostname fields
      timestamp: () => `,"ts":"${new Date().toISOString()}"`,
      formatters: { level: (label) => ({ level: label }) }, // "info" instead of 30
    },
    requestIdHeader: REQUEST_ID_HEADER, // use the caller's X-Request-ID when present...
    genReqId: () => randomUUID(), // ...otherwise generate one
    logController: new LogController({
      requestIdLogLabel: "request_id",
      disableRequestLogging: true, // we write exactly one line per request in onResponse
    }),
  });

  app.addHook("onRequest", async (request, reply) => {
    reply.header(REQUEST_ID_HEADER, request.id);
  });

  app.addHook("onResponse", async (request, reply) => {
    // routeOptions.url is the route pattern (e.g. "/healthz"). It is undefined
    // when no route matched; those requests share the label "unmatched" so
    // random URLs can't create an unlimited number of metric series.
    const route = request.routeOptions.url ?? "unmatched";
    const labels = { method: request.method, route, status: String(reply.statusCode) };
    metrics.requests.inc(labels);
    metrics.duration.observe(labels, reply.elapsedTime / 1000);

    request.log.info(
      {
        method: request.method,
        route,
        path: request.url.split("?")[0],
        status: reply.statusCode,
        duration_ms: Math.round(reply.elapsedTime),
      },
      "request",
    );
  });

  // Errors in the format of ARCHITECTURE.md §2.2.
  app.setErrorHandler(async (error, request, reply) => {
    // Schema validation failed (bad or missing parameter).
    if (error instanceof Error && "validation" in error) {
      return reply.code(400).send({ error: { code: "VALIDATION_ERROR", message: error.message } });
    }
    request.log.error({ error: String(error) }, "request failed");
    return reply.code(500).send({ error: { code: "INTERNAL", message: "something went wrong" } });
  });

  app.setNotFoundHandler(async (_request, reply) => {
    return reply.code(404).send({ error: { code: "NOT_FOUND", message: "route not found" } });
  });

  // Liveness: the process is alive.
  app.get("/healthz", async () => ({ status: "ok" }));

  // Readiness: only when MongoDB answers within 2 s.
  app.get("/readyz", async (request, reply) => {
    try {
      await withTimeout(options.repo.ping(), READY_TIMEOUT_MS);
      return { status: "ok" };
    } catch (err) {
      request.log.warn({ error: String(err) }, "not ready: database unreachable");
      return reply.code(503).send({ status: "unavailable" });
    }
  });

  app.get("/metrics", async (_request, reply) => {
    reply.header("content-type", metrics.registry.contentType);
    return metrics.registry.metrics();
  });

  registerCatalogRoutes(app, options.repo);

  return app;
}

// withTimeout rejects when promise has not settled after ms milliseconds.
function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  let timer: NodeJS.Timeout | undefined;
  const timeout = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => reject(new Error(`timed out after ${ms} ms`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}
