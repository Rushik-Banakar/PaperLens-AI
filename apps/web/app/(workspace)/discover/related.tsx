"use client";

import { ArrowLeft, LoaderCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { useSession } from "@/components/session";
import { Button, ErrorNote } from "@/components/ui";
import { findRelated, type FoundPaper, type Related, type RelatedTo } from "@/lib/api";
import { FoundPaperCard } from "./found-paper";

const GROUPS = [
  {
    name: "foundations",
    title: "Good to read first",
    badge: "Cited by this paper",
    text: "The most cited papers in its reference list. It builds on them.",
  },
  {
    name: "references",
    title: "More of its references",
    badge: "Cited by this paper",
    text: "Other papers in its reference list, the most cited first.",
  },
  {
    name: "cited_by",
    title: "Papers that build on it",
    badge: "Cites this paper",
    text: "The most cited papers that have this paper in their reference list.",
  },
  {
    name: "similar",
    title: "Similar papers",
    badge: "Similar topic",
    text: "OpenAlex thinks these are about the same topic. We know of no citation between them.",
  },
] as const;

type RelatedPapersProps = {
  center: RelatedTo;
  backLabel: string;
  onBack: () => void;
  onRelated: (paper: FoundPaper) => void;
};

/** Papers around one paper. Render it with a key that changes with the paper. */
export function RelatedPapers({ center, backLabel, onBack, onRelated }: RelatedPapersProps) {
  const { explainError } = useSession();
  const [found, setFound] = useState<Related | null>(null);
  const [problem, setProblem] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    findRelated(center).then(
      (related) => current && setFound(related),
      (error) => current && setProblem(explainError(error)),
    );
    return () => {
      current = false;
    };
    // The key of this component changes with "center".
  }, [attempt, explainError]);

  function markAdded(added: FoundPaper, id: string) {
    const mark = (papers: FoundPaper[]) =>
      papers.map((paper) => (paper === added ? { ...paper, paper_id: id } : paper));
    setFound(
      (old) =>
        old && {
          ...old,
          foundations: mark(old.foundations),
          references: mark(old.references),
          cited_by: mark(old.cited_by),
          similar: mark(old.similar),
        },
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <Button look="quiet" className="self-start !px-2" onClick={onBack}>
        <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
        {backLabel}
      </Button>
      {problem && (
        <div className="flex flex-col items-start gap-3">
          <ErrorNote>{problem}</ErrorNote>
          <Button
            look="secondary"
            onClick={() => {
              setProblem("");
              setAttempt(attempt + 1);
            }}
          >
            Try again
          </Button>
        </div>
      )}
      {!found && !problem && (
        <p role="status" className="flex items-center gap-2 text-secondary">
          <LoaderCircle aria-hidden="true" className="size-4 shrink-0 animate-spin" />
          Asking OpenAlex about this paper
        </p>
      )}
      {found && (
        <>
          <div>
            <p className="text-small text-secondary">Papers around</p>
            <h2 className="break-words text-xl font-semibold">{found.title}</h2>
          </div>
          {found.problems.map((text) => (
            <p key={text} className="rounded-md bg-highlight px-3 py-2 text-small">
              {text} Some papers are missing here.
            </p>
          ))}
          {found.reference_count === 0 && (
            <p className="rounded-md bg-highlight px-3 py-2 text-small">
              OpenAlex has no reference list for this paper, so we cannot show what it builds on.
            </p>
          )}
          {GROUPS.map(({ name, title, badge, text }) =>
            found[name].length > 0 ? (
              <section key={name} aria-labelledby={`${name}-heading`} className="flex flex-col gap-3">
                <div>
                  <h3 id={`${name}-heading`} className="flex flex-wrap items-center gap-3 text-title">
                    {title}
                    <span className="rounded bg-highlight px-2 py-0.5 text-label text-accent">
                      {badge}
                    </span>
                  </h3>
                  <p className="mt-1 text-small text-secondary">{text}</p>
                </div>
                <ul className="flex flex-col gap-4">
                  {found[name].map((paper) => (
                    <FoundPaperCard
                      key={paper.link + paper.title}
                      paper={paper}
                      onAdded={(id) => markAdded(paper, id)}
                      onRelated={() => onRelated(paper)}
                    />
                  ))}
                </ul>
              </section>
            ) : null,
          )}
        </>
      )}
    </div>
  );
}
