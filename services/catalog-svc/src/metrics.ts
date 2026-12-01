import { Counter, Histogram, Registry, collectDefaultMetrics } from "prom-client";

const labelNames = ["method", "route", "status"] as const;

// Each app gets its own registry, so tests can build several apps without
// "metric already registered" errors.
export function createMetrics() {
  const registry = new Registry();
  collectDefaultMetrics({ register: registry }); // process_* and nodejs_* (memory, event loop)

  const requests = new Counter({
    name: "http_requests_total",
    help: "HTTP requests handled, by method, route and status.",
    labelNames,
    registers: [registry],
  });
  const duration = new Histogram({
    name: "http_request_duration_seconds",
    help: "HTTP request duration in seconds, by method, route and status.",
    labelNames,
    registers: [registry],
  });

  return { registry, requests, duration };
}
