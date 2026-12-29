import { expect, test } from "vitest";
import type { Paper } from "./api";
import { describeSource, findFileProblem, formatSize, isJustAdded } from "./papers";

test("explains why a file cannot be uploaded", () => {
  expect(findFileProblem({ name: "Paper.PDF", size: 1000 })).toBe("");
  expect(findFileProblem({ name: "paper.docx", size: 1000 })).toContain("PDF");
  expect(findFileProblem({ name: "paper.pdf", size: 25 * 1024 * 1024 + 1 })).toContain("25 MB");
  expect(findFileProblem({ name: "paper.pdf", size: 0 })).toContain("empty");
});

test("shows sizes in a readable way", () => {
  expect([10, 300_000, 4_404_019].map(formatSize)).toEqual(["1 KB", "293 KB", "4.2 MB"]);
});

test("knows which papers may still be prepared for questions", () => {
  const paper = { status: "ready", page_count: null, created_at: "2026-12-29T10:00:00Z" } as Paper;
  const after = (minutes: number) => Date.parse(paper.created_at) + minutes * 60_000;
  expect(isJustAdded(paper, after(1))).toBe(true);
  expect(isJustAdded(paper, after(6))).toBe(false);
  expect(isJustAdded({ ...paper, page_count: 12 }, after(1))).toBe(false); // Was a PDF.
});

test("describes where a paper came from", () => {
  const paper = { authors: ["A", "B", "C", "D"], arxiv_id: "1706.03762", file_name: "x.pdf" };
  expect(describeSource(paper)).toBe("A, B, C et al. · arXiv:1706.03762");
  expect(describeSource({ ...paper, authors: [], arxiv_id: null })).toBe("x.pdf");
});
