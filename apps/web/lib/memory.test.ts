import { describe, expect, it } from "vitest";
import type { RememberedConcept } from "./api";
import { conceptLink, levelFor, toReview } from "./memory";

describe("levelFor", () => {
  const understood = { status: "understood", needs_review: false } as const;

  it("goes one level deeper for understood concepts", () => {
    expect(levelFor("beginner", understood)).toBe("intermediate");
    expect(levelFor("intermediate", understood)).toBe("advanced");
    expect(levelFor("advanced", understood)).toBe("advanced");
  });

  it("uses the user's own level for everything else", () => {
    expect(levelFor("beginner")).toBe("beginner");
    expect(levelFor("beginner", { status: "learning", needs_review: false })).toBe("beginner");
    expect(levelFor("beginner", { status: "understood", needs_review: true })).toBe("beginner");
    expect(levelFor(null)).toBe("intermediate");
  });
});

it("suggests old and unfinished concepts", () => {
  const concept = (key: string, status: "learning" | "understood", needs_review = false) =>
    ({ key, name: key, status, needs_review, changed_at: "" }) as RememberedConcept;
  const all = [concept("a", "understood", true), concept("b", "learning"), concept("c", "understood")];
  expect(toReview(all).map(({ key }) => key)).toEqual(["a", "b"]);
  expect(toReview(Array(9).fill(all[1]))).toHaveLength(4);
});

it("links to a concept in the graph", () => {
  expect(conceptLink("c++ & more")).toBe("/graph?concept=c%2B%2B%20%26%20more");
});
