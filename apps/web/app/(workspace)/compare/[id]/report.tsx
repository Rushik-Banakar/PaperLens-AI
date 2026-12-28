"use client";

import { ArrowLeft, Download, LoaderCircle, MessageSquareText, Sparkles } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useCallback, useState } from "react";
import { Button, buttonClass, ErrorNote } from "@/components/ui";
import {
  type Benchmark,
  type ComparedPaper,
  type Comparison,
  type ComparisonPoint,
  getComparison,
} from "@/lib/api";
import { comparisonAsPdf } from "@/lib/comparison-pdf";
import {
  buildTimeline,
  describeMonth,
  findMissing,
  isShared,
  nameOf,
} from "@/lib/comparisons";
import { AI_REQUESTS_PER_DAY } from "@/lib/demo";
import { makePdf } from "@/lib/pdf";
import { usePolled } from "@/lib/use-polled";
import { ComparisonTable } from "./comparison-table";
import { Places } from "./places";
import { Questions } from "./questions";
import { useWriting } from "./use-writing";

const never = () => false;

export function Report({ id }: { id: string }) {
  const load = useCallback(() => getComparison(id), [id]);
  const { value, problem } = usePolled(load, never);
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <Link
        href="/compare"
        className="flex items-center gap-2 self-start text-small text-secondary hover:text-ink"
      >
        <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
        All comparisons
      </Link>
      <ErrorNote>{problem}</ErrorNote>
      {!value && !problem && <p role="status">Loading the comparison</p>}
      {value && <ReportBody saved={value} />}
    </div>
  );
}

function ReportBody({ saved }: { saved: Comparison }) {
  const [comparison, setComparison] = useState(saved);
  const { step, isWaiting, problem, write } = useWriting(comparison, setComparison);
  const [isExporting, setIsExporting] = useState(false);
  const [exportProblem, setExportProblem] = useState("");
  const { papers, analysis, questions } = comparison;
  const content = analysis?.content;
  const isDeleted = papers.some((paper) => !paper.paper_id);
  const requests = findMissing(papers).length + 1;
  const hasTable = papers.some((paper) => paper.items.length > 0);
  const left = papers.flatMap(({ paper_id }) => paper_id ?? []);

  async function download() {
    setIsExporting(true);
    setExportProblem("");
    try {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await makePdf(comparisonAsPdf(comparison)));
      link.download = "paper-comparison.pdf";
      link.click();
      URL.revokeObjectURL(link.href);
    } catch {
      setExportProblem("The PDF could not be made. Please try again.");
    } finally {
      setIsExporting(false);
    }
  }

  return (
    <>
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="break-words text-headline">{papers.map(({ name }) => name).join(" · ")}</h1>
          <p className="mt-1 text-secondary">
            {papers.length} papers side by side. Every statement links to its passages.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link href={`/compare?papers=${left.join(",")}`} className={buttonClass("secondary")}>
            Change Papers
          </Link>
          {analysis && (
            <>
              <Button look="secondary" busy={isExporting} onClick={download}>
                <Download aria-hidden="true" className="size-4" strokeWidth={1.75} />
                Export as PDF
              </Button>
              <a href="#questions" className={buttonClass()}>
                <MessageSquareText aria-hidden="true" className="size-4" strokeWidth={1.75} />
                Ask Across Papers
              </a>
            </>
          )}
        </div>
      </header>
      <ErrorNote>{exportProblem}</ErrorNote>

      {isDeleted && (
        <p className="rounded-md bg-highlight px-3 py-2 text-small">
          A paper of this comparison was deleted, so links to it no longer work. To write the
          comparison again, choose “Change Papers”.
        </p>
      )}

      {!analysis && !step && !isDeleted && (
        <div className="flex flex-col items-start gap-4 rounded-xl border border-line bg-surface p-6">
          <p>
            {requests === 1
              ? "All papers are summarized. The AI can now compare them with 1 request."
              : `The AI first summarizes each paper and then compares them. This takes ${requests} of your ${AI_REQUESTS_PER_DAY} AI requests per day, and a few minutes. The summaries are saved for later.`}
          </p>
          <p className="text-small text-secondary">
            Short passages of the papers are sent to an external AI service.
          </p>
          <Button onClick={() => write(false)}>
            <Sparkles aria-hidden="true" className="size-4" strokeWidth={1.75} />
            {hasTable ? "Continue" : "Write Comparison"}
          </Button>
        </div>
      )}
      {step && (
        <div className="rounded-xl border border-line bg-surface p-4">
          <p role="status" className="flex items-center gap-2">
            <LoaderCircle aria-hidden="true" className="size-4 shrink-0 animate-spin" />
            {step}
          </p>
          <p className="mt-1 text-small text-secondary">
            {isWaiting
              ? "The free AI service needs a short break. This continues by itself in about a minute."
              : "Please keep this page open. Finished steps are saved."}
          </p>
        </div>
      )}
      {problem && (
        <div className="flex flex-col items-start gap-3">
          <ErrorNote>{problem.message}</ErrorNote>
          {problem.code === "CONSENT_REQUIRED" && (
            <Link href="/settings" className={buttonClass("secondary")}>
              Open Settings
            </Link>
          )}
        </div>
      )}

      {hasTable && <ComparisonTable papers={papers} />}

      {content && (
        <>
          <p className="self-start rounded bg-highlight px-2 py-1 text-label">
            Written by AI from the summaries above · Not original author text
          </p>
          <div className="grid gap-6 lg:grid-cols-2">
            {content.conclusion && (
              <Card title="Conclusion" isWide>
                <PointView point={content.conclusion} papers={papers} />
              </Card>
            )}
            <Card title="Key similarities">
              <Points points={content.similarities} papers={papers} />
              {content.similarities.length === 0 && (
                <p className="text-secondary">The AI named none that we could check.</p>
              )}
            </Card>
            <Card title="Key differences">
              <Points points={content.differences} papers={papers} />
              {content.differences.length === 0 && (
                <p className="text-secondary">The AI named none that we could check.</p>
              )}
            </Card>
            <Card title="Conflicting findings">
              <Points points={content.conflicts} papers={papers} />
              {content.conflicts.length === 0 && (
                <p className="text-secondary">
                  None found in the summaries. The full papers may still disagree on details.
                </p>
              )}
            </Card>
            <Card title="Timeline">
              <Timeline papers={papers} />
            </Card>
            <Card title="Measured results" isWide>
              <Benchmarks benchmarks={content.benchmarks} papers={papers} />
            </Card>
          </div>
          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <p className="text-small text-secondary">
              Written by {analysis.model}. AI can be wrong, so check important facts in the papers.
              {analysis.is_outdated && " A summary has changed since then."}
            </p>
            {!isDeleted && (
              <Button look="secondary" busy={step !== ""} onClick={() => write(true)}>
                Write Again
              </Button>
            )}
          </footer>
          <Questions
            comparison={comparison}
            onAnswer={(question) =>
              setComparison((old) => ({ ...old, questions: [...old.questions, question] }))
            }
          />
        </>
      )}
      {!content && questions.length > 0 && <Questions comparison={comparison} />}
    </>
  );
}

type CardProps = { title: string; isWide?: boolean; children: ReactNode };

function Card({ title, isWide = false, children }: CardProps) {
  return (
    <section
      className={`flex min-w-0 flex-col gap-4 rounded-xl border border-line bg-surface p-6 ${isWide ? "lg:col-span-2" : ""}`}
    >
      <h2 className="text-title">{title}</h2>
      {children}
    </section>
  );
}

type PointsProps = { points: ComparisonPoint[]; papers: ComparedPaper[] };

function Points({ points, papers }: PointsProps) {
  if (points.length === 0) return null;
  return (
    <ul className="flex flex-col gap-4">
      {points.map((point) => (
        <li key={point.title + point.text}>
          <PointView point={point} papers={papers} />
        </li>
      ))}
    </ul>
  );
}

function PointView({ point, papers }: { point: ComparisonPoint; papers: ComparedPaper[] }) {
  return (
    <div className="flex flex-col gap-1">
      <p className="break-words">
        {point.title && <strong>{point.title}: </strong>}
        {point.text}
      </p>
      <Places places={point.places} papers={papers} />
    </div>
  );
}

function Timeline({ papers }: { papers: ComparedPaper[] }) {
  const known = buildTimeline(papers);
  const unknown = papers.filter((paper) => !paper.published);
  return (
    <>
      {known.length > 0 && (
        <ol className="flex flex-col gap-3 border-l border-line-strong pl-4">
          {known.map((paper) => (
            <li key={paper.number}>
              <p className="text-label text-secondary">{describeMonth(paper.published!)}</p>
              <p className="break-words">{paper.title}</p>
            </li>
          ))}
        </ol>
      )}
      {unknown.length > 0 && (
        <p className="break-words text-small text-secondary">
          Date not known: {unknown.map(({ name }) => name).join(", ")}
        </p>
      )}
      <p className="text-small text-secondary">
        The dates show when a paper first appeared on arXiv. Its number contains the month.
      </p>
    </>
  );
}

type BenchmarksProps = { benchmarks: Benchmark[]; papers: ComparedPaper[] };

function Benchmarks({ benchmarks, papers }: BenchmarksProps) {
  if (benchmarks.length === 0) {
    return <p className="text-secondary">The summaries name no results with a dataset and a metric.</p>;
  }
  return (
    <>
      <p className="text-small text-secondary">
        Only results with the same dataset and the same metric can be compared. Even then, check that
        both papers used the same settings.
      </p>
      <ul className="divide-y divide-line border-y border-line">
        {benchmarks.map((benchmark) => (
          <li
            key={benchmark.dataset + benchmark.metric}
            className="flex flex-wrap items-baseline gap-x-6 gap-y-1 py-3"
          >
            <span className="min-w-0 flex-1 basis-60 break-words font-medium">
              {benchmark.dataset} · {benchmark.metric}
            </span>
            <span className="flex flex-1 basis-60 flex-col break-words">
              {benchmark.results.map(({ paper, value }) => (
                <span key={paper + value}>
                  {nameOf(papers, paper)}: {value}
                </span>
              ))}
            </span>
            <span
              className={`rounded px-2 py-0.5 text-label ${isShared(benchmark) ? "bg-highlight" : "border border-line bg-background text-secondary"}`}
            >
              {isShared(benchmark) ? "Same dataset and metric" : "Not comparable"}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}
