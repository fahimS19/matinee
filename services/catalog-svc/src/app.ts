import { randomUUID } from "node:crypto";
import Fastify, { LogController, type FastifyInstance } from "fastify";
import { createMetrics } from "./metrics.js";

export const SERVICE_NAME = "catalog-svc";
const REQUEST_ID_HEADER = "x-request-id";

// buildApp creates the Fastify app without starting it, so tests can call it
// with app.inject() and no network port.
export function buildApp(options: { logLevel?: string } = {}): FastifyInstance {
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

  // Liveness: the process is alive.
  app.get("/healthz", async () => ({ status: "ok" }));

  // Readiness: will check MongoDB once the service has a database.
  app.get("/readyz", async () => ({ status: "ok" }));

  app.get("/metrics", async (_request, reply) => {
    reply.header("content-type", metrics.registry.contentType);
    return metrics.registry.metrics();
  });

  return app;
}
