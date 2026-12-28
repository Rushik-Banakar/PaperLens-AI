"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ThemeButton } from "@/components/theme-button";
import { buttonClass, ErrorNote, PageLoading } from "@/components/ui";
import { type Figure, getFigures, type PaperFigures } from "@/lib/api";
import { figureHash, figureName, findLinked } from "@/lib/figures";
import { usePolled } from "@/lib/use-polled";
import { FigureDetails } from "./figure-details";
import { FigureViewer } from "./figure-viewer";

const never = () => false;

export function FiguresPage({ id }: { id: string }) {
  const load = useCallback(() => getFigures(id), [id]);
  const { value, problem } = usePolled(load, never);

  if (value) return <Explorer paperId={id} paper={value} />;
  if (!problem) return <PageLoading />;
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 px-6">
      <ErrorNote>{problem}</ErrorNote>
      <Link href="/library" className={buttonClass("secondary")}>
        Return to Library
      </Link>
    </main>
  );
}

const KINDS = [
  { kind: "figure", title: "Figures" },
  { kind: "table", title: "Tables" },
] as const;

function Explorer({ paperId, paper }: { paperId: string; paper: PaperFigures }) {
  const { figures } = paper;
  const [selected, setSelected] = useState<Figure | undefined>(
    () => findLinked(figures, window.location.hash) ?? figures[0],
  );
  const [isExpanded, setIsExpanded] = useState(false);

  function select(figure: Figure) {
    setSelected(figure);
    // So that a reload or a copied link opens the same figure.
    window.history.replaceState(null, "", figureHash(figure.position));
    window.scrollTo(0, 0);
  }

  function expand(isNowExpanded: boolean) {
    setIsExpanded(isNowExpanded);
    window.scrollTo(0, 0);
  }

  useEffect(() => {
    const onHashChange = () =>
      setSelected((now) => findLinked(figures, window.location.hash) ?? now);
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, [figures]);

  const readerLink = `/library/${paperId}/read${selected ? `#block-${selected.position}` : ""}`;
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 flex min-h-14 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-surface px-4 py-2 md:px-6">
        <Link href={readerLink} className={buttonClass("quiet", "!px-2")}>
          <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
          <span className="max-sm:sr-only">Back to Reader</span>
        </Link>
        <h1 className="min-w-0 flex-1 truncate text-title">
          {paper.title}
          {paper.arxiv_id && (
            <span className="ml-3 font-mono text-small font-normal text-secondary max-md:hidden">
              arXiv:{paper.arxiv_id}
            </span>
          )}
        </h1>
        <div
          role="group"
          aria-label="Kind"
          className="flex rounded-md border border-line bg-background p-1"
        >
          {KINDS.map(({ kind, title }) => {
            const ofThisKind = figures.filter((figure) => figure.kind === kind);
            return (
              <button
                key={kind}
                type="button"
                aria-pressed={selected?.kind === kind}
                disabled={ofThisKind.length === 0}
                onClick={() => selected?.kind !== kind && select(ofThisKind[0])}
                className={`rounded border px-3 py-1 text-label disabled:opacity-60 ${
                  selected?.kind === kind
                    ? "border-line bg-surface"
                    : "border-transparent text-secondary hover:text-ink"
                }`}
              >
                {title} ({ofThisKind.length})
              </button>
            );
          })}
        </div>
        <ThemeButton />
      </header>

      {selected ? (
        <main className={isExpanded ? "" : "lg:grid lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]"}>
          <div
            className={`flex flex-col gap-4 p-4 md:p-6 ${
              isExpanded ? "" : "lg:sticky lg:top-14 lg:h-[calc(100dvh-3.5rem)]"
            }`}
          >
            <nav aria-label={selected.kind === "table" ? "Tables" : "Figures"}>
              <ul className="flex gap-2 overflow-x-auto p-0.5">
                {figures
                  .filter(({ kind }) => kind === selected.kind)
                  .map((figure) => (
                    <li key={figure.position} className="shrink-0">
                      <button
                        type="button"
                        aria-current={figure === selected ? "true" : undefined}
                        title={figure.caption}
                        onClick={() => select(figure)}
                        className={`rounded-md border px-3 py-1 text-label ${
                          figure === selected
                            ? "border-accent bg-accent text-on-accent"
                            : "border-line bg-surface text-secondary hover:text-ink"
                        }`}
                      >
                        {figureName(figure)}
                      </button>
                    </li>
                  ))}
              </ul>
            </nav>
            <FigureViewer
              key={selected.position}
              paperId={paperId}
              figure={selected}
              isExpanded={isExpanded}
              onExpand={expand}
            />
          </div>
          <FigureDetails
            key={`details ${selected.position}`}
            paperId={paperId}
            figure={selected}
            className={
              isExpanded
                ? "mx-auto max-w-3xl border-x border-t border-line"
                : "border-line max-lg:border-t lg:border-l"
            }
          />
        </main>
      ) : (
        <main className="mx-auto max-w-md px-6 py-20 text-center">
          <p className="text-title">No figures or tables were found</p>
          <p className="mt-2 text-secondary">
            This paper may have none, or they could not be recognized in the PDF.
          </p>
        </main>
      )}
    </div>
  );
}
