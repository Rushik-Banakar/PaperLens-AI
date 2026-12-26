import { describe, expect, it } from "vitest";
import type { FoundPaper } from "./api";
import {
  addPage,
  describeAuthors,
  describeCitations,
  describeSources,
  sortPapers,
  yearChoices,
} from "./discovery";

const PAPER: FoundPaper = {
  title: "RAG",
  authors: ["Ada", "Bob"],
  author_count: 2,
  year: 2020,
  venue: "",
  abstract: "",
  reason: "",
  sources: ["arxiv", "openalex"],
  arxiv_id: "2005.11401",
  openalex_id: "W1",
  citations: 35104,
  is_open: true,
  link: "https://arxiv.org/abs/2005.11401",
  paper_id: null,
};

describe("texts", () => {
  it("describes a paper", () => {
    expect(describeAuthors(PAPER)).toBe("Ada, Bob");
    expect(describeAuthors({ ...PAPER, author_count: 12 })).toBe("Ada, Bob et al.");
    expect(describeAuthors({ ...PAPER, authors: [], author_count: 0 })).toBe("Authors not listed");
    expect(describeCitations(PAPER)).toBe("35,104 citations (OpenAlex)");
    expect(describeCitations({ citations: 1 })).toBe("1 citation (OpenAlex)");
    expect(describeCitations({ citations: null })).toBe("arXiv does not count citations");
    expect(describeSources(PAPER)).toBe("arXiv + OpenAlex");
  });

  it("counts years from today", () => {
    expect(yearChoices(2026)[0]).toEqual({ value: 2025, label: "Since 2025" });
  });
});

it("does not repeat papers on the next page", () => {
  const other = { ...PAPER, arxiv_id: null, openalex_id: "W2" };
  expect(addPage([PAPER], [{ ...PAPER, title: "Again" }, other])).toEqual([PAPER, other]);
});

it("sorts without changing the original order", () => {
  const unknown = { ...PAPER, citations: null, year: 2026 };
  const papers = [unknown, PAPER];
  expect(sortPapers(papers, "match")).toEqual([unknown, PAPER]);
  expect(sortPapers(papers, "cited")).toEqual([PAPER, unknown]);
  expect(sortPapers([PAPER, unknown], "newest")).toEqual([unknown, PAPER]);
  expect(papers).toEqual([unknown, PAPER]);
});
