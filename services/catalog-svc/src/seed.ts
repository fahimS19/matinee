// npm run seed: loads the sample catalog (movies, halls, shows for today and
// the next 7 days in Asia/Dhaka) into MongoDB. Upserts by _id, never deletes,
// so it is safe to run every day (later as a Kubernetes Job, same image).
import type { Db } from "mongodb";
import { dhakaToday } from "./dhaka.js";
import { logLine, plainLogger } from "./log.js";
import { connectMongo } from "./mongo.js";
import { generateCatalog } from "./seed-data.js";

// upsertAll replaces each document by _id, inserting it when it is missing.
async function upsertAll(db: Db, collection: string, docs: { _id: string }[]): Promise<void> {
  const operations = docs.map((doc) => ({
    replaceOne: { filter: { _id: doc._id }, replacement: doc, upsert: true },
  }));
  const result = await db.collection<{ _id: string }>(collection).bulkWrite(operations);
  logLine("info", "seeded", {
    collection,
    documents: docs.length,
    inserted: result.upsertedCount,
    updated: result.modifiedCount,
    unchanged: result.matchedCount - result.modifiedCount,
  });
}

const mongoUri = process.env.MONGODB_URI ?? "";
if (mongoUri === "") {
  logLine("error", "MONGODB_URI is not set");
  process.exit(1);
}

const today = dhakaToday(new Date());
const catalog = generateCatalog(today);
logLine("info", "seed starting", { firstDay: today, shows: catalog.shows.length });

try {
  const { client, db } = await connectMongo(mongoUri, plainLogger);
  try {
    await upsertAll(db, "movies", catalog.movies);
    await upsertAll(db, "halls", catalog.halls);
    await upsertAll(db, "shows", catalog.shows);
  } finally {
    await client.close();
  }
  logLine("info", "seed done");
} catch (err) {
  logLine("error", "seed failed", { error: String(err) });
  process.exit(1);
}
