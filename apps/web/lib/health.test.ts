import { afterEach, expect, test, vi } from "vitest";
import { getSystemStatus } from "./health";

function mockBackend(status: number, body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json(body, { status })),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("reports everything up when the backend is healthy", async () => {
  mockBackend(200, { status: "healthy", database: "up" });
  expect(await getSystemStatus()).toEqual({ api: "up", database: "up" });
});

test("reports only the database down when the backend returns 503", async () => {
  mockBackend(503, { status: "unhealthy", database: "down" });
  expect(await getSystemStatus()).toEqual({ api: "up", database: "down" });
});

test("reports the database as unknown when the backend is unreachable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
  expect(await getSystemStatus()).toEqual({ api: "down", database: "unknown" });
});

test("does not trust an unexpected response", async () => {
  mockBackend(200, { hello: "world" });
  expect(await getSystemStatus()).toEqual({ api: "up", database: "unknown" });
});
