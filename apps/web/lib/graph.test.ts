import { describe, expect, it } from "vitest";
import type { ShownConcept, ShownEdge } from "./api";
import { capitalize, layOut, NODE } from "./graph";

const concepts = (keys: string): ShownConcept[] =>
  [...keys].map((key) => ({
    key,
    name: key,
    status: "unknown",
    needs_review: false,
    subject: "",
    is_in_papers: true,
  }));
const needs = (...pairs: string[]): ShownEdge[] =>
  pairs.map(([first, then]) => ({ first, then, kind: "needs", origin: "list" }));

describe("layout", () => {
  it("puts a concept above everything it needs", () => {
    const places = layOut(concepts("dcba"), needs("ab", "bc", "ac", "cd"));
    const heights = [..."abcd"].map((key) => places.get(key)!.y);
    expect(heights).toEqual([...heights].sort((one, other) => other - one));
    expect(new Set(heights).size).toBe(4);
  });

  it("ends when concepts need each other", () => {
    expect(layOut(concepts("abc"), needs("ab", "bc", "ca")).size).toBe(3);
  });

  it("puts single concepts below the others", () => {
    const places = layOut(concepts("abx"), needs("ab"));
    expect(places.get("x")!.y).toBeGreaterThan(places.get("a")!.y);
  });

  it("never puts two concepts at the same place", () => {
    const keys = "abcdefghijklmnopqrstuvwx";
    const places = [...layOut(concepts(keys), needs("am", "bm", "cn")).values()];
    expect(places).toHaveLength(24);
    for (const [index, one] of places.entries()) {
      for (const other of places.slice(index + 1)) {
        const isApart =
          Math.abs(one.x - other.x) >= NODE.width || Math.abs(one.y - other.y) >= NODE.height;
        expect(isApart).toBe(true);
      }
    }
  });

  it("works without concepts", () => {
    expect(layOut([], []).size).toBe(0);
  });
});

it("writes names with a capital letter", () => {
  expect(capitalize("self-attention")).toBe("Self-attention");
  expect(capitalize("word2vec")).toBe("word2vec");
  expect(capitalize("k-means")).toBe("k-means");
  expect(capitalize("BERT")).toBe("BERT");
});
