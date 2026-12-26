/** Rules for comparing papers. No React here. */

import type { Benchmark, ComparedPaper, PaperPlace, SummaryItem } from "./api";

export const MIN_PAPERS = 2;
export const MAX_PAPERS = 5;

/** The rows of the table: topics of the summaries. */
export const ROWS = [
  ["problem", "Research problem"],
  ["method", "Method"],
  ["architecture", "Model architecture"],
  ["data", "Training data"],
  ["results", "Results"],
  ["contributions", "Key contributions"],
  ["limitations", "Limitations"],
  ["future", "Future work"],
] as const;

export const findItem = (paper: ComparedPaper, topic: string): SummaryItem | undefined =>
  paper.items.find((item) => item.topic === topic);

/** The parts of summaries that must be written before the papers can be compared. */
export function findMissing(papers: ComparedPaper[]): { paper: ComparedPaper; part: string }[] {
  return papers.flatMap((paper) => paper.missing_parts.map((part) => ({ paper, part })));
}

/** "2017-06" becomes "June 2017". */
export function describeMonth(month: string): string {
  const [year, number] = month.split("-").map(Number);
  return new Date(year, number - 1).toLocaleDateString("en", { month: "long", year: "numeric" });
}

/** Papers with a known date, the oldest first. */
export function buildTimeline(papers: ComparedPaper[]): ComparedPaper[] {
  return papers
    .filter((paper) => paper.published)
    .sort((one, other) => one.published!.localeCompare(other.published!));
}

export const isShared = ({ results }: Benchmark) =>
  new Set(results.map(({ paper }) => paper)).size > 1;

export const nameOf = (papers: ComparedPaper[], number: number) =>
  papers.find((paper) => paper.number === number)?.name ?? "Unknown paper";

/** Where a statement comes from, or null if that paper was deleted. */
export function placeLink(papers: ComparedPaper[], place: PaperPlace): string | null {
  const id = papers.find(({ number }) => number === place.paper)?.paper_id;
  return id ? `/library/${id}/read#block-${place.position}` : null;
}
