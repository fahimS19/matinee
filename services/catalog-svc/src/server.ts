import { buildApp } from "./app.js";

const SHUTDOWN_TIMEOUT_MS = 20_000;

const port = Number(process.env.PORT ?? "8080");
const app = buildApp({ logLevel: process.env.LOG_LEVEL ?? "info" });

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
