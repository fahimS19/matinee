import { buildApp } from "./app.js";
import { logLine, plainLogger } from "./log.js";
import { connectMongo } from "./mongo.js";
import { MongoCatalogRepository } from "./repository.js";

const SHUTDOWN_TIMEOUT_MS = 20_000;

const port = Number(process.env.PORT ?? "8080");
const mongoUri = process.env.MONGODB_URI ?? "";

// Fail fast on missing configuration, before accepting any traffic.
// The URI may contain a password, so it is never logged.
if (mongoUri === "") {
  logLine("error", "MONGODB_URI is not set");
  process.exit(1);
}

let mongo: Awaited<ReturnType<typeof connectMongo>>;
try {
  mongo = await connectMongo(mongoUri, plainLogger);
} catch (err) {
  logLine("error", "cannot connect to MongoDB", { error: String(err) });
  process.exit(1);
}

const app = buildApp({
  logLevel: process.env.LOG_LEVEL ?? "info",
  repo: new MongoCatalogRepository(mongo.db),
});

// app.close() first waits for in-flight requests, then runs onClose hooks,
// so the database connection is closed only when nothing uses it any more.
app.addHook("onClose", async () => {
  await mongo.client.close();
});

// On SIGTERM (Kubernetes) or SIGINT (Ctrl+C): stop accepting new requests,
// let in-flight ones finish, then exit. Force-exit if that takes too long.
async function shutdown(signal: string): Promise<void> {
  app.log.info({ signal }, "shutting down");
  const timer = setTimeout(() => {
    app.log.error("shutdown did not finish in time");
    process.exit(1);
  }, SHUTDOWN_TIMEOUT_MS);
  timer.unref(); // don't keep the process alive just for this timer

  await app.close();
  app.log.info("stopped");
  process.exit(0);
}

process.once("SIGTERM", () => void shutdown("SIGTERM"));
process.once("SIGINT", () => void shutdown("SIGINT"));

try {
  await app.listen({ host: "0.0.0.0", port });
} catch (err) {
  app.log.error(err, "server failed to start");
  process.exit(1);
}
