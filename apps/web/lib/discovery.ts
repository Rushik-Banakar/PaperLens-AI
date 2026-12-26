/** Rules for finding new papers. No React here. */

import type { FoundPaper, SearchDomain } from "./api";

export const DOMAINS: Record<SearchDomain, string> = {
  all: "All areas",
  learning: "Machine learning",
  language: "Language and LLMs",
  vision: "Computer vision",
  retrieval: "Search and retrieval",
};

export const SORTS = { match: "Best match", cited: "Most cited", newest: "Newest" };
export type Sort = keyof typeof SORTS;

const SOURCE_NAMES = { arxiv: "arXiv", openalex: "OpenAlex" };

export const describeSources = ({ sources }: Pick<FoundPaper, "sources">) =>
  sources.map((source) => SOURCE_NAMES[source]).join(" + ");

/** "Since 2025", ... The years are counted from today. */
export function yearChoices(thisYear: number): { value: number; label: string }[] {
  return [1, 3, 5, 10].map((years) => ({
    value: thisYear - years,
    label: `Since ${thisYear - years}`,
  }));
}

export function describeAuthors({ authors, author_count }: FoundPaper): string {
  const more = author_count > authors.length ? " et al." : "";
  return authors.length > 0 ? authors.join(", ") + more : "Authors not listed";
}

export function describeCitations({ citations }: Pick<FoundPaper, "citations">): string {
  if (citations === null) return "arXiv does not count citations";
  const word = citations === 1 ? "citation" : "citations";
  return `${citations.toLocaleString("en")} ${word} (OpenAlex)`;
}

/** The same paper has the same key on every page of results. */
export const paperKey = ({ arxiv_id, openalex_id, link }: FoundPaper) =>
  arxiv_id ?? openalex_id ?? link;

export function addPage(papers: FoundPaper[], more: FoundPaper[]): FoundPaper[] {
  const known = new Set(papers.map(paperKey));
  return [...papers, ...more.filter((paper) => !known.has(paperKey(paper)))];
}

/** Only changes the order of papers that are already on the page. */
export function sortPapers(papers: FoundPaper[], sort: Sort): FoundPaper[] {
  if (sort === "match") return papers;
  const value = (paper: FoundPaper) => (sort === "cited" ? paper.citations : paper.year) ?? -1;
  return [...papers].sort((one, other) => value(other) - value(one));
}
