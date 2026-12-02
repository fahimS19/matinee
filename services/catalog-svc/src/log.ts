// A plain JSON log line with the fields of ARCHITECTURE.md §2.2, for code that
// runs without Fastify's logger: server startup (before the app exists) and
// the seed command.
import { SERVICE_NAME } from "./app.js";

export function logLine(level: "info" | "warn" | "error", msg: string, fields: object = {}): void {
  console.log(JSON.stringify({ ts: new Date().toISOString(), level, service: SERVICE_NAME, msg, ...fields }));
}

// plainLogger has the shape connectMongo expects.
export const plainLogger = {
  info: (fields: object, msg: string) => logLine("info", msg, fields),
  warn: (fields: object, msg: string) => logLine("warn", msg, fields),
};
