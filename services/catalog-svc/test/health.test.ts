import { describe, expect, it } from "vitest";
import { buildApp } from "../src/app.js";

describe("GET /healthz", () => {
  it("returns 200 {status: ok} and echoes X-Request-ID", async () => {
    const app = buildApp({ logLevel: "silent" });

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
