// Opens the MongoDB connection used by the server and the seed command.
import { MongoClient, type Db } from "mongodb";
import { ensureIndexes } from "./repository.js";

export const DATABASE_NAME = "catalog";

// Same rule as the PostgreSQL schema step of the Go services (ADR-035): a pod
// that starts before MongoDB waits a little instead of crash-looping at once.
const RETRY_EVERY_MS = 2_000;
const RETRY_FOR_MS = 30_000;

type Logger = {
  info(fields: object, msg: string): void;
  warn(fields: object, msg: string): void;
};

// connectMongo connects and creates the indexes, retrying every 2 s for up to
// 30 s while MongoDB is unreachable. It throws the last error after that.
export async function connectMongo(uri: string, log: Logger): Promise<{ client: MongoClient; db: Db }> {
  // serverSelectionTimeoutMS: give up on an operation after 2 s when no server
  // answers (the driver's default is 30 s), so /readyz and requests fail fast.
  const client = new MongoClient(uri, { serverSelectionTimeoutMS: 2_000 });
  const db = client.db(DATABASE_NAME);
  const deadline = Date.now() + RETRY_FOR_MS;

  for (;;) {
    try {
      await client.connect();
      await ensureIndexes(db);
      log.info({}, "database indexes ready");
      return { client, db };
    } catch (err) {
      if (Date.now() > deadline) {
        await client.close();
        throw err;
      }
      log.warn({ error: String(err), retry_in: "2s" }, "database not ready, retrying");
      await new Promise((resolve) => setTimeout(resolve, RETRY_EVERY_MS));
    }
  }
}
