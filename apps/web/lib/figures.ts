/** Rules for the figure explorer. No React here. */

import type { Figure, FigureAnalysis, FigureQuestion } from "./api";
import { NO_PAGE, pageSuffix } from "./article";
import { plainText } from "./chat";

/** "Figure 2, part 1", or "Table on page 4" if the paper gives it no number. */
export function figureName({ label, part, kind, page }: Figure): string {
  if (!label) {
    const name = kind === "table" ? "Table" : "Figure";
    return page === NO_PAGE ? name : `${name} on page ${page}`;
  }
  return part ? `${label}, part ${part}` : label;
}

/** The caption without the label, because the page shows that separately. */
export function captionText({ caption, label }: Figure): string {
  if (!label) return caption;
  return caption.replace(/^\s*(?:figure|fig|table)\b\.?\s*[\w.]+?[.:|]?\s+/i, "");
}

export const PART_TITLES: Record<FigureAnalysis["kind"], string> = {
  diagram: "Components",
  chart: "Axes and lines",
  table: "Rows and columns",
  image: "What is in it",
};

/** Links to the reader and from it: "#figure-20" is the figure in block 20. */
export const figureHash = (position: number) => `#figure-${position}`;

export function findLinked(figures: Figure[], hash: string): Figure | undefined {
  const position = /^#figure-(\d+)$/.exec(hash)?.[1];
  return figures.find((figure) => figure.position === Number(position ?? NaN));
}

/** The text of a note made from an explanation and the questions about it. */
export function figureAsNote(
  figure: Figure,
  analysis: FigureAnalysis,
  questions: FigureQuestion[],
  model: string,
): string {
  const list = (lines: string[]) => lines.map((line) => `- ${line}`).join("\n");
  const { overview, purpose, how_to_read, parts, findings, from_picture } = analysis;
  const unsure = " (check this in the original)";
  return [
    `${figureName(figure)}${pageSuffix(figure.page)} (AI explanation, ${model})`,
    !from_picture && "The AI has not seen the picture, only its caption and the text.",
    figure.caption,
    [overview, purpose].filter(Boolean).join(" "),
    how_to_read && `How to read it\n${how_to_read}`,
    parts.length > 0 &&
      `${PART_TITLES[analysis.kind]}\n${list(parts.map(({ name, role }) => `${name}: ${role}`))}`,
    findings.length > 0 &&
      `Findings\n${list(
        findings.map(({ text, is_confirmed }) => text + (is_confirmed === false ? unsure : "")),
      )}`,
    ...questions.map(({ question, answer }) => {
      const blind = answer.from_picture ? "" : " (answered without seeing the picture)";
      return `${question}\n${answer.text}${blind}`;
    }),
  ]
    .filter((text): text is string => Boolean(text))
    .map(plainText)
    .join("\n\n");
}
