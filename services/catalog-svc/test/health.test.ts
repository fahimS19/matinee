import { describe, expect, it } from "vitest";
import { buildApp } from "../src/app.js";
import { FakeRepository } from "./fake-repository.js";

describe("GET /healthz", () => {
  it("returns 200 {status: ok} and echoes X-Request-ID", async () => {
    const app = buildApp({ logLevel: "silent", repo: new FakeRepository() });

    const res = await app.inject({
      method: "GET",
      url: "/healthz",
      headers: { "x-request-id": "test-123" },
    });

    expect(res.statusCode).toBe(200);
    expect(res.json()).toEqual({ status: "ok" });
    expect(res.headers["x-request-id"]).toBe("test-123");
    await app.close();
  });
});

describe("GET /readyz", () => {
  it("returns 200 when MongoDB answers", async () => {
    const app = buildApp({ logLevel: "silent", repo: new FakeRepository() });
    const res = await app.inject({ method: "GET", url: "/readyz" });
    expect(res.statusCode).toBe(200);
    expect(res.json()).toEqual({ status: "ok" });
    await app.close();
  });

  it("returns 503 when MongoDB is unreachable", async () => {
    const repo = new FakeRepository();
    repo.pingError = new Error("connect ECONNREFUSED");
    const app = buildApp({ logLevel: "silent", repo });
    const res = await app.inject({ method: "GET", url: "/readyz" });
    expect(res.statusCode).toBe(503);
    expect(res.json()).toEqual({ status: "unavailable" });
    await app.close();
  });
});
