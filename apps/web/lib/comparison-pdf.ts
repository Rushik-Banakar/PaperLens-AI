/** Lays the comparison report out as a PDF. No React here. */

import type { Content, TableCell, TDocumentDefinitions } from "pdfmake/interfaces";
import type { Comparison, ComparisonPoint, PaperPlace } from "./api";
import { describePlace, plainText } from "./chat";
import { describeMonth, findItem, isShared, nameOf, ROWS } from "./comparisons";

const INK = "#0f172a";
const GRAY = "#64748b";
const LINE = "#cbd5e1";
const SHADE = "#f1f5f9";

export function comparisonAsPdf(comparison: Comparison): TDocumentDefinitions {
  const { papers, analysis, questions } = comparison;
  const title = `Comparison: ${papers.map(({ name }) => name).join(", ")}`;
  const result = analysis?.content;

  const heading = (text: string): Content => ({ text, style: "heading" });
  const source = (text: string): Content => ({ text, style: "source" });
  const where = (place: PaperPlace) => `${nameOf(papers, place.paper)}, ${describePlace(place)}`;
  const point = ({ title, text, places }: ComparisonPoint): Content => ({
    stack: [
      { text: [{ text: title && `${title}: `, bold: true }, text] },
      source(places.map(where).join("; ")),
    ],
    margin: [0, 0, 0, 8],
  });

  const content: Content[] = [{ text: title, style: "title" }];
  if (analysis) {
    content.push({
      text: `Written by AI (${analysis.model}) from summaries of the papers. Check important facts in the originals.`,
      color: GRAY,
      margin: [0, 0, 0, 8],
    });
  }
  content.push(
    {
      ul: papers.map(({ title, arxiv_id }) =>
        arxiv_id
          ? { text: `${title} (arXiv:${arxiv_id})`, link: `https://arxiv.org/abs/${arxiv_id}` }
          : title,
      ),
      margin: [0, 0, 0, 12],
    },
    {
      table: {
        headerRows: 1,
        widths: [70, ...papers.map(() => "*")],
        body: tableRows(comparison),
      },
      layout: {
        hLineWidth: () => 0.5,
        vLineWidth: () => 0.5,
        hLineColor: () => LINE,
        vLineColor: () => LINE,
        paddingTop: () => 5,
        paddingBottom: () => 5,
      },
      fontSize: 8,
    },
  );
  if (result) {
    if (result.conclusion) content.push(heading("Conclusion"), point(result.conclusion));
    if (result.similarities.length > 0) {
      content.push(heading("Key similarities"), ...result.similarities.map(point));
    }
    if (result.differences.length > 0) {
      content.push(heading("Key differences"), ...result.differences.map(point));
    }
    content.push(heading("Conflicting findings"), ...result.conflicts.map(point));
    if (result.conflicts.length === 0) content.push("None found in the summaries.");
    if (result.benchmarks.length > 0) {
      const lines = result.benchmarks.map((benchmark) => {
        const values = benchmark.results
          .map(({ paper, value }) => `${nameOf(papers, paper)} ${value}`)
          .join("; ");
        const note = isShared(benchmark) ? "" : " (cannot be compared)";
        return `${benchmark.dataset}, ${benchmark.metric}: ${values}${note}`;
      });
      content.push(heading("Measured results"), { ul: lines });
    }
  }
  if (questions.length > 0) content.push(heading("Questions"));
  for (const { question, answer } of questions) {
    content.push({
      stack: [
        { text: question, bold: true, margin: [0, 0, 0, 3] },
        plainText(answer.text).replace(/\[C(\d+)\]/g, "[$1]"),
        ...answer.sources.map((place) => source(`[${place.number}] ${where(place)}`)),
      ],
      margin: [0, 0, 0, 10],
    });
  }

  return {
    info: { title },
    pageSize: "A4",
    // Three or more columns need the wide side of the page.
    pageOrientation: papers.length > 2 ? "landscape" : "portrait",
    pageMargins: 40,
    defaultStyle: { font: "DejaVu", fontSize: 9, lineHeight: 1.25, color: INK },
    styles: {
      title: { fontSize: 16, bold: true, margin: [0, 0, 0, 6] },
      heading: { fontSize: 12, bold: true, margin: [0, 14, 0, 6] },
      source: { fontSize: 7, color: GRAY, margin: [0, 2, 0, 0] },
    },
    footer: (page, pages) => ({
      text: `PaperLens AI · Page ${page} of ${pages}`,
      alignment: "center",
      fontSize: 7,
      color: GRAY,
      margin: [0, 14, 0, 0],
    }),
    content,
  };
}

function tableRows({ papers }: Comparison): TableCell[][] {
  const head = (text: string): TableCell => ({ text, bold: true, fillColor: SHADE });
  return [
    [head(""), ...papers.map(({ name }) => head(name))],
    [
      head("First on arXiv"),
      ...papers.map(({ published }) => (published ? describeMonth(published) : "Not known")),
    ],
    ...ROWS.map(([topic, label]) => [
      head(label),
      ...papers.map((paper): TableCell => {
        if (!paper.paper_id) return { text: "This paper was deleted", color: GRAY };
        const item = findItem(paper, topic);
        if (!item?.text) return { text: "Not reported", color: GRAY };
        return [item.text, { text: item.sources.map(describePlace).join("; "), style: "source" }];
      }),
    ]),
  ];
}
