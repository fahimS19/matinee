import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getMe, listMovies, newRequestId, request, setUnauthorizedHandler } from "./api";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

// Replaces the global fetch with one that returns `response` and records calls.
function stubFetch(response: Response | Error) {
  const fetchMock = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(async () => {
    if (response instanceof Error) {
      throw response;
    }
    return response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function headersOf(fetchMock: ReturnType<typeof stubFetch>): Record<string, string> {
  return fetchMock.mock.calls[0][1].headers as Record<string, string>;
}

async function caught(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    expect(error).toBeInstanceOf(ApiError);
    return error as ApiError;
  }
  throw new Error("expected the call to fail");
}

afterEach(() => {
  vi.unstubAllGlobals();
  setUnauthorizedHandler(() => {});
});

describe("api request", () => {
  it("calls the relative path and returns the JSON body", async () => {
    const fetchMock = stubFetch(json(200, [{ id: "mv-001" }]));

    const movies = await listMovies();

    expect(movies).toEqual([{ id: "mv-001" }]);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/catalog/movies");
  });

  it("sends a new X-Request-ID on every call", async () => {
    const first = stubFetch(json(200, []));
    await listMovies();
    const second = stubFetch(json(200, []));
    await listMovies();

    const firstId = headersOf(first)["X-Request-ID"];
    expect(firstId).toMatch(UUID);
    expect(headersOf(second)["X-Request-ID"]).toMatch(UUID);
    expect(headersOf(second)["X-Request-ID"]).not.toBe(firstId);
  });

  it("adds the Bearer token when given, and none otherwise", async () => {
    const withToken = stubFetch(json(200, { name: "Ana" }));
    await getMe("tok-123");
    expect(headersOf(withToken).Authorization).toBe("Bearer tok-123");

    const without = stubFetch(json(200, []));
    await listMovies();
    expect(headersOf(without).Authorization).toBeUndefined();
  });

  it("sends a JSON body with its content type", async () => {
    const fetchMock = stubFetch(json(201, { holdId: "h1" }));

    await request("POST", "/api/booking/holds", { token: "t", body: { showId: "s1", seats: ["A1"] } });

    const init = fetchMock.mock.calls[0][1];
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"showId":"s1","seats":["A1"]}');
    expect(headersOf(fetchMock)["Content-Type"]).toBe("application/json");
  });

  it("turns the error body into an ApiError with the request id", async () => {
    const fetchMock = stubFetch(json(409, { error: { code: "SEAT_TAKEN", message: "seat C5 is taken" } }));

    const error = await caught(request("POST", "/api/booking/holds", { token: "t", body: {} }));

    expect(error.status).toBe(409);
    expect(error.code).toBe("SEAT_TAKEN");
    expect(error.message).toBe("seat C5 is taken");
    expect(error.requestId).toBe(headersOf(fetchMock)["X-Request-ID"]);
  });

  it("gives a non-JSON error page (proxy, gateway) an HTTP_<status> code", async () => {
    stubFetch(new Response("<html>Bad Gateway</html>", { status: 502 }));

    const error = await caught(listMovies());

    expect(error.status).toBe(502);
    expect(error.code).toBe("HTTP_502");
  });

  it("turns a network failure into an ApiError with status 0", async () => {
    const fetchMock = stubFetch(new TypeError("Failed to fetch"));

    const error = await caught(listMovies());

    expect(error.status).toBe(0);
    expect(error.code).toBe("NETWORK_ERROR");
    expect(error.requestId).toBe(headersOf(fetchMock)["X-Request-ID"]);
  });

  it("calls the unauthorized handler on 401 only when a token was sent", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);

    stubFetch(json(401, { error: { code: "INVALID_CREDENTIALS", message: "wrong" } }));
    await caught(request("POST", "/api/users/login", { body: {} }));
    expect(handler).not.toHaveBeenCalled();

    stubFetch(json(401, { error: { code: "UNAUTHORIZED", message: "expired" } }));
    await caught(getMe("old-token"));
    expect(handler).toHaveBeenCalledOnce();
  });

  it("returns no data for 204 No Content", async () => {
    stubFetch(new Response(null, { status: 204 }));

    await expect(request("DELETE", "/api/booking/holds/h1", { token: "t" })).resolves.toBeNull();
  });
});

describe("newRequestId", () => {
  it("builds a v4 UUID even without crypto.randomUUID (plain-HTTP DEV)", () => {
    // A crypto object without randomUUID, like a browser on http://matinee.local.
    const real = globalThis.crypto;
    vi.stubGlobal("crypto", { getRandomValues: (a: Uint8Array<ArrayBuffer>) => real.getRandomValues(a) });

    expect(newRequestId()).toMatch(UUID);
  });
});
