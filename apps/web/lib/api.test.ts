import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  errorMessage,
  getProfile,
  isSignedOut,
  listPapers,
  logIn,
  logOut,
  updateProfile,
  uploadPaper,
} from "./api";

const PROFILE = { id: "1", email: "a@example.com", display_name: "A", revision: 1 };
const SIGNED_OUT = { code: "NOT_SIGNED_IN", message: "Please sign in." };

const fetchMock = vi.fn<typeof fetch>();
const calledPaths = () => fetchMock.mock.calls.map(([url]) => String(url));

function reply(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), { status });
}

beforeEach(() => vi.stubGlobal("fetch", fetchMock));
afterEach(() => {
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

test("returns the profile", async () => {
  fetchMock.mockResolvedValueOnce(reply(200, PROFILE));
  expect(await getProfile()).toEqual(PROFILE);
});

test("renews an expired session once, then repeats the request", async () => {
  fetchMock
    .mockResolvedValueOnce(reply(401, SIGNED_OUT))
    .mockResolvedValueOnce(reply(200, { expires_in: 900 }))
    .mockResolvedValueOnce(reply(200, PROFILE));

  expect(await updateProfile(1, { display_name: "A" })).toEqual(PROFILE);
  expect(calledPaths()).toEqual(["/api/v1/me", "/api/v1/auth/refresh", "/api/v1/me"]);
  expect(fetchMock.mock.calls[2][1]?.body).toBe('{"expected_revision":1,"display_name":"A"}');
});

test("gives up when the session cannot be renewed", async () => {
  fetchMock.mockImplementation(async () => reply(401, SIGNED_OUT));
  const error = await getProfile().catch((thrown: unknown) => thrown);
  expect(isSignedOut(error)).toBe(true);
  expect(calledPaths()).toEqual(["/api/v1/me", "/api/v1/auth/refresh"]);
});

test("requests that fail together share one renewal", async () => {
  let renewed = false;
  fetchMock.mockImplementation(async (url) => {
    if (String(url).endsWith("/auth/refresh")) {
      renewed = true;
      return reply(200, { expires_in: 900 });
    }
    return renewed ? reply(200, PROFILE) : reply(401, SIGNED_OUT);
  });

  await Promise.all([getProfile(), getProfile(), getProfile()]);
  expect(calledPaths().filter((path) => path.endsWith("/auth/refresh"))).toHaveLength(1);
});

test("a wrong password does not trigger a renewal", async () => {
  fetchMock.mockResolvedValueOnce(reply(401, { code: "INVALID_CREDENTIALS", message: "Wrong." }));
  await expect(logIn({ email: "a@example.com", password: "x" })).rejects.toThrow("Wrong.");
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test("accepts an empty reply", async () => {
  fetchMock.mockResolvedValueOnce(reply(204));
  await expect(logOut()).resolves.toBeUndefined();
});

test("explains network failures and replies that are not from the API", async () => {
  fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  await expect(getProfile()).rejects.toThrow("Cannot reach PaperLens AI");

  fetchMock.mockResolvedValueOnce(new Response("Internal Server Error", { status: 500 }));
  await expect(getProfile()).rejects.toThrow("not available right now");
});

test("says when the email address is the problem", async () => {
  const details = [{ field: "email", message: "value is not a valid email address" }];
  fetchMock.mockResolvedValueOnce(
    reply(422, { code: "INVALID_INPUT", message: "Please check the highlighted fields.", details }),
  );
  await expect(logIn({ email: "a@b", password: "x" })).rejects.toThrow("valid email address");
});

test("sends a PDF as it is, with a safe version of its name", async () => {
  const file = new File(["%PDF-"], "\u8ad6\u6587 1.pdf");
  fetchMock.mockResolvedValueOnce(reply(202, { paper: {}, already_existed: false }));
  await uploadPaper(file);
  const request = fetchMock.mock.calls[0][1];
  expect(request?.body).toBe(file);
  expect(request?.headers).toEqual({
    "Content-Type": "application/pdf",
    "X-File-Name": "%E8%AB%96%E6%96%87%201.pdf",
  });
});

test("only sends the filters that are used", async () => {
  fetchMock.mockResolvedValueOnce(reply(200, { items: [], total: 0 }));
  await listPapers({ search: "a&b", status: "", limit: 20, offset: 0 });
  expect(calledPaths()).toEqual(["/api/v1/papers?search=a%26b&limit=20"]);
});

test("never shows internal error text", () => {
  expect(errorMessage(new Error("secret detail"))).toBe("Something went wrong. Please try again.");
});
