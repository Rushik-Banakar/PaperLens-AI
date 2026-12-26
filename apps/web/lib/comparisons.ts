/** Rules for comparing papers. No React here. */

import type {
  Benchmark,
  ComparedPaper,
  Comparison,
  ComparisonPoint,
  PaperPlace,
  SummaryItem,
} from "./api";
import { describePlace, plainText } from "./chat";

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

/** The whole report as a Markdown file. */
export function comparisonAsMarkdown({ papers, analysis, questions }: Comparison): string {
  const cell = (text: string) => text.replaceAll("|", "\\|").replaceAll("\n", " ");
  const row = (cells: string[]) => `| ${cells.map(cell).join(" | ")} |`;
  const where = (places: PaperPlace[]) =>
    places.map((place) => `${nameOf(papers, place.paper)}, ${describePlace(place)}`).join("; ");
  const points = (title: string, list: ComparisonPoint[], none = "") =>
    list.length === 0
      ? none && `## ${title}\n\n${none}`
      : `## ${title}\n\n${list
          .map((point) => `- **${point.title || "Point"}:** ${point.text} (${where(point.places)})`)
          .join("\n")}`;

  const table = ROWS.map(([topic, label]) =>
    row([
      label,
      ...papers.map((paper) => {
        if (!paper.paper_id) return "This paper was deleted";
        const item = findItem(paper, topic);
        if (!item?.text) return "Not reported";
        return `${item.text} (${item.sources.map(describePlace).join("; ")})`;
      }),
    ]),
  );
  const content = analysis?.content;
  return [
    `# Comparison: ${papers.map(({ name }) => name).join(", ")}`,
    analysis &&
      `Written by AI (${analysis.model}) from summaries of the papers. Check important facts in the originals.`,
    papers
      .map(({ title, arxiv_id }) => `- ${title}${arxiv_id ? ` (arXiv:${arxiv_id})` : ""}`)
      .join("\n"),
    [
      row(["", ...papers.map(({ name }) => name)]),
      row(["---", ...papers.map(() => "---")]),
      row([
        "First on arXiv",
        ...papers.map(({ published }) => (published ? describeMonth(published) : "Not known")),
      ]),
      ...table,
    ].join("\n"),
    content?.conclusion && `## Conclusion\n\n${content.conclusion.text}`,
    content && points("Similarities", content.similarities),
    content && points("Differences", content.differences),
    content && points("Conflicting findings", content.conflicts, "None found in the summaries."),
    content &&
      content.benchmarks.length > 0 &&
      `## Measured results\n\n${content.benchmarks
        .map(
          (benchmark) =>
            `- ${benchmark.dataset}, ${benchmark.metric}: ${benchmark.results
              .map(({ paper, value }) => `${nameOf(papers, paper)} ${value}`)
              .join("; ")}${isShared(benchmark) ? "" : " (cannot be compared)"}`,
        )
        .join("\n")}`,
    questions.length > 0 &&
      `## Questions\n\n${questions
        .map(({ question, answer }) => {
          const sources = answer.sources
            .map((source) => `[${source.number}] ${where([source])}`)
            .join("; ");
          const text = plainText(answer.text).replace(/\[C(\d+)\]/g, "[$1]");
          return `**${question}**\n\n${text}${sources && `\n\nSources: ${sources}`}`;
        })
        .join("\n\n")}`,
  ]
    .filter(Boolean)
    .join("\n\n");
}
