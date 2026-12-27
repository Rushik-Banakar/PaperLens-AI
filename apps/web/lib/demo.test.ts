import { afterEach, expect, it, vi } from "vitest";
import { waitUntilAwake } from "./demo";

afterEach(() => vi.unstubAllGlobals());

it("asks again until the server answers", async () => {
  const fetch = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("asleep"))
    .mockResolvedValueOnce({ ok: false })
    .mockResolvedValueOnce({ ok: true });
  vi.stubGlobal("fetch", fetch);
  expect(await waitUntilAwake({ pause: 1 })).toBe(true);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("gives up in the end", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false }));
  expect(await waitUntilAwake({ patience: 20, pause: 5 })).toBe(false);
});
