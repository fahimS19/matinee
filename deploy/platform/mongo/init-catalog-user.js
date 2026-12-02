// Creates the catalog-svc login (ADR-043). The official mongo image runs the
// scripts in /docker-entrypoint-initdb.d once, on an empty data directory only,
// with mongosh logged in as the root user.
//
// catalog_svc may read and write the "catalog" database only: enough for the
// service (reads, createIndexes) and the seed (upserts). The root login is
// used for nothing else. The password comes from the environment.
const password = process.env.CATALOG_SVC_DB_PASSWORD;
if (!password) {
  throw new Error("CATALOG_SVC_DB_PASSWORD is not set");
}

db.getSiblingDB("catalog").createUser({
  user: "catalog_svc",
  pwd: password,
  roles: [{ role: "readWrite", db: "catalog" }],
});

print("matinee catalog login created");
