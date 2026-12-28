import Link from "next/link";
import type { ReactNode } from "react";
import type { ComparedPaper } from "@/lib/api";
import { describeMonth, findItem, ROWS } from "@/lib/comparisons";
import { Places } from "./places";

/** The topics of the summaries, with one column for each paper. */
export function ComparisonTable({ papers }: { papers: ComparedPaper[] }) {
  return (
    <div className="flex flex-col gap-2">
      <p className="text-small text-secondary md:hidden">Swipe the table to see the other papers.</p>
      <div
        role="region"
        aria-label="Comparison table"
        tabIndex={0}
        className="overflow-x-auto rounded-xl border border-line bg-surface"
      >
        <table
          className="w-full table-fixed border-collapse text-left align-top"
          style={{ minWidth: 110 + papers.length * 240 }}
        >
          <colgroup>
            <col className="w-[110px] sm:w-[160px]" />
            {papers.map(({ number }) => (
              <col key={number} />
            ))}
          </colgroup>
          <thead>
            <tr className="bg-background align-top">
              <RowHead>Topic</RowHead>
              {papers.map((paper) => (
                <th key={paper.number} scope="col" className="border-l border-line p-4 font-normal">
                  {paper.paper_id ? (
                    <Link
                      href={`/library/${paper.paper_id}/read`}
                      className="break-words text-title hover:underline"
                    >
                      {paper.title}
                    </Link>
                  ) : (
                    <span className="break-words text-title text-secondary">{paper.title}</span>
                  )}
                  <span className="mt-1 block break-words text-small text-secondary">
                    {paper.paper_id ? describePaper(paper) : "This paper was deleted"}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr className="border-t border-line align-top">
              <RowHead>First on arXiv</RowHead>
              {papers.map(({ number, published }) => (
                <Cell key={number}>
                  {published ? describeMonth(published) : <Missing>Not known</Missing>}
                </Cell>
              ))}
            </tr>
            {ROWS.map(([topic, label]) => (
              <tr key={topic} className="border-t border-line align-top">
                <RowHead>{label}</RowHead>
                {papers.map((paper) => (
                  <Cell key={paper.number}>
                    <TopicText paper={paper} topic={topic} papers={papers} />
                  </Cell>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

type TopicTextProps = { paper: ComparedPaper; topic: string; papers: ComparedPaper[] };

function TopicText({ paper, topic, papers }: TopicTextProps) {
  const item = findItem(paper, topic);
  if (!paper.paper_id) return <Missing>Deleted</Missing>;
  if (!item) return <Missing>Not written yet</Missing>;
  if (!item.text) return <Missing>Not reported in the passages that the AI read</Missing>;
  const places = item.sources.map((source) => ({ ...source, paper: paper.number }));
  return (
    <div className="flex flex-col gap-2">
      <p className="break-words">{item.text}</p>
      <Places places={places} papers={papers} showNames={false} />
    </div>
  );
}

function RowHead({ children }: { children: ReactNode }) {
  return (
    <th scope="row" className="sticky left-0 bg-background p-3 text-label sm:p-4">
      {children}
    </th>
  );
}

function Cell({ children }: { children: ReactNode }) {
  return <td className="border-l border-line p-4">{children}</td>;
}

function Missing({ children }: { children: ReactNode }) {
  return <span className="text-secondary">{children}</span>;
}

function describePaper({ authors, arxiv_id }: ComparedPaper): string {
  const first = authors[0] && authors[0] + (authors.length > 1 ? " et al." : "");
  return [first, arxiv_id && `arXiv:${arxiv_id}`].filter(Boolean).join(" · ");
}
