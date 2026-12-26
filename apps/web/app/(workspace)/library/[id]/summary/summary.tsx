"use client";

import { ArrowLeft, Bookmark, BookmarkCheck, BookOpenText, LoaderCircle, Sparkles } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote } from "@/components/ui";
import {
  ApiError,
  createNote,
  getPaper,
  getSummary,
  type Paper,
  type Summary,
  type SummaryItem,
  type SummaryPart,
  type SummarySection,
  summarize,
} from "@/lib/api";
import { describePlace, PARTS, summaryAsNote, TOPICS, type Topic } from "@/lib/chat";
import { describeSource } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";

const never = () => false;

export function SummaryView({ id }: { id: string }) {
  const load = useCallback(async () => {
    const [paper, summary] = await Promise.all([getPaper(id), getSummary(id)]);
    return { paper, summary };
  }, [id]);
  const { value, problem } = usePolled(load, never);
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <Link
        href="/library"
        className="flex items-center gap-2 self-start text-small text-secondary hover:text-ink"
      >
        <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
        Return to Library
      </Link>
      <ErrorNote>{problem}</ErrorNote>
      {!value && !problem && <p role="status">Loading the summary</p>}
      {value && <SummaryPageBody paper={value.paper} summary={value.summary} />}
    </div>
  );
}

type Problem = { code: string; message: string };

function SummaryPageBody({ paper, summary }: { paper: Paper; summary: Summary }) {
  const { explainError } = useSession();
  const [parts, setParts] = useState<SummaryPart[]>(summary.parts);
  const [view, setView] = useState<"topics" | "sections">("topics");
  const [writing, setWriting] = useState<string | null>(null); // The part that is being written.
  const [problem, setProblem] = useState<Problem | null>(null);
  const [saved, setSaved] = useState(false);
  const isOpen = useRef(true);
  useEffect(() => {
    isOpen.current = true;
    return () => {
      isOpen.current = false; // Do not start further parts after leaving the page.
    };
  }, []);

  const written = PARTS.flatMap((name) => parts.find(({ part }) => part === name) ?? []);
  const items = written.flatMap((part) => part.items);
  const models = [...new Set(written.map((part) => part.model))].join(" and ");
  const isComplete = written.length === PARTS.length;

  /** One after the other: together they would be too much for the free plan. */
  async function write(names: readonly string[], replace: boolean) {
    setProblem(null);
    try {
      for (const name of names) {
        if (!isOpen.current) return;
        setWriting(name);
        const part = await summarize(paper.id, name, replace);
        setParts((all) => [...all.filter((old) => old.part !== name), part]);
        setSaved(false);
      }
    } catch (error) {
      setProblem({
        code: error instanceof ApiError ? error.code : "",
        message: explainError(error),
      });
    } finally {
      setWriting(null);
    }
  }

  async function save() {
    try {
      await createNote({
        kind: "note",
        paper_id: paper.id,
        body: summaryAsNote(items, models),
      });
      setSaved(true);
    } catch (error) {
      setProblem({ code: "", message: explainError(error) });
    }
  }

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_200px]">
      <div className="flex min-w-0 flex-col gap-6">
        <header className="flex flex-col gap-4 border-b border-line pb-6">
          <p className="self-start rounded bg-highlight px-2 py-1 text-label">
            AI-Generated Summary · Not original author text
          </p>
          <h1 className="break-words font-serif text-[32px] font-semibold leading-tight">
            {paper.title}
          </h1>
          <p className="break-words text-small text-secondary">{describeSource(paper)}</p>
          <div className="flex flex-wrap items-center gap-2">
            <Link href={`/library/${paper.id}/read`} className={buttonClass()}>
              <BookOpenText aria-hidden="true" className="size-4" strokeWidth={1.75} />
              Open Article
            </Link>
            {items.length > 0 && (
              <Button look="secondary" disabled={saved} onClick={save}>
                {saved ? (
                  <BookmarkCheck aria-hidden="true" className="size-4" strokeWidth={1.75} />
                ) : (
                  <Bookmark aria-hidden="true" className="size-4" strokeWidth={1.75} />
                )}
                {saved ? "Saved to My Notes" : "Save Summary"}
              </Button>
            )}
            <div
              role="group"
              aria-label="Kind of summary"
              className="flex gap-1 rounded-md border border-line bg-background p-1 sm:ml-auto"
            >
              {(["topics", "sections"] as const).map((choice) => (
                <button
                  key={choice}
                  type="button"
                  aria-pressed={view === choice}
                  onClick={() => setView(choice)}
                  className={`rounded border px-3 py-1.5 text-label ${
                    view === choice
                      ? "border-line bg-surface text-ink"
                      : "border-transparent text-secondary hover:text-ink"
                  }`}
                >
                  {choice === "topics" ? "Structured Summary" : "Section-wise"}
                </button>
              ))}
            </div>
          </div>
        </header>

        {problem && (
          <div className="flex flex-col gap-3">
            <ErrorNote>{problem.message}</ErrorNote>
            {problem.code === "CONSENT_REQUIRED" && (
              <Link href="/settings" className={buttonClass("secondary", "self-start")}>
                Open Settings
              </Link>
            )}
          </div>
        )}

        {view === "topics" ? (
          <>
            {items.map((item) => (
              <TopicView key={item.topic} item={item} paperId={paper.id} />
            ))}
            {writing && !isComplete && (
              <Status>
                Writing part {Math.min(written.length + 1, PARTS.length)} of {PARTS.length}...
              </Status>
            )}
            {!isComplete && !writing && (
              <div className="flex flex-col items-start gap-4 rounded-lg border border-line bg-surface p-6">
                <p>
                  {items.length > 0
                    ? "This summary is not complete yet."
                    : "Get a structured overview of this paper, from the research problem to the limitations. Short passages of the paper are sent to an external AI service."}
                </p>
                <Button
                  onClick={() =>
                    write(
                      PARTS.filter((name) => !written.some(({ part }) => part === name)),
                      false,
                    )
                  }
                >
                  <Sparkles aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  {items.length > 0 ? "Write the Rest" : "Write Summary"}
                </Button>
              </div>
            )}
            {isComplete && (
              <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                <p className="text-small text-secondary">
                  Written by {models}. AI can be wrong, so check important facts in the paper.
                  {written.some((part) => part.is_outdated) && " A better version can be written now."}
                </p>
                <Button look="secondary" busy={writing !== null} onClick={() => write(PARTS, true)}>
                  {writing ? "Writing" : "Write Again"}
                </Button>
              </footer>
            )}
          </>
        ) : (
          <>
            {summary.sections.length === 0 && (
              <p className="text-secondary">No sections were found in this paper.</p>
            )}
            {summary.sections.map((section) => (
              <SectionView
                key={section.part}
                paperId={paper.id}
                section={section}
                written={parts.find(({ part }) => part === section.part)}
                isWriting={writing === section.part}
                disabled={writing !== null}
                onWrite={(replace) => write([section.part], replace)}
              />
            ))}
          </>
        )}
      </div>

      {view === "topics" && items.length > 0 && (
        <nav aria-label="On this page" className="border-l border-line pl-6 max-lg:hidden">
          <div className="sticky top-20 flex flex-col gap-3">
            <p className="text-label text-secondary">On this page</p>
            {items.map(({ topic }) => (
              <a key={topic} href={`#${topic}`} className="text-small text-secondary hover:text-ink">
                {TOPICS[topic as Topic]}
              </a>
            ))}
          </div>
        </nav>
      )}
    </div>
  );
}

function TopicView({ item, paperId }: { item: SummaryItem; paperId: string }) {
  return (
    <section id={item.topic} className="flex scroll-mt-20 flex-col gap-2 border-b border-line pb-6">
      <h2 className="text-xl font-semibold">{TOPICS[item.topic as Topic]}</h2>
      {item.text ? (
        <>
          <p className="break-words font-serif text-[17px] leading-[29px]">{item.text}</p>
          <p className="flex flex-wrap gap-2 text-label text-secondary">
            Evidence:
            {item.sources.map((source) => (
              <Link
                key={source.position}
                href={`/library/${paperId}/read#block-${source.position}`}
                title={source.section}
                className="font-mono underline hover:text-ink"
              >
                {describePlace(source)}
              </Link>
            ))}
          </p>
        </>
      ) : (
        <p className="text-secondary">Not found in the passages that the AI read.</p>
      )}
    </section>
  );
}

type SectionViewProps = {
  paperId: string;
  section: SummarySection;
  written?: SummaryPart;
  isWriting: boolean;
  disabled: boolean;
  onWrite: (replace: boolean) => void;
};

function SectionView({ paperId, section, written, isWriting, disabled, onWrite }: SectionViewProps) {
  return (
    <section className="flex flex-col gap-2 border-b border-line pb-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="break-words text-xl font-semibold">{section.title}</h2>
        <Link
          href={`/library/${paperId}/read#block-${section.position}`}
          className="text-label text-secondary hover:text-ink hover:underline"
        >
          Open in Paper
        </Link>
      </div>
      {written && (
        <p className="break-words font-serif text-[17px] leading-[29px]">{written.items[0].text}</p>
      )}
      {written && written.coverage < 95 && (
        <p className="text-small text-secondary">
          This section is long, so the AI read about {written.coverage}% of it.
        </p>
      )}
      {isWriting ? (
        <Status>Writing...</Status>
      ) : (
        <Button
          look={written ? "quiet" : "secondary"}
          className={`self-start ${written ? "!px-0" : ""}`}
          disabled={disabled}
          aria-label={`${written ? "Write again" : "Summarize"}: ${section.title}`}
          onClick={() => onWrite(written !== undefined)}
        >
          {written ? "Write again" : "Summarize"}
        </Button>
      )}
    </section>
  );
}

function Status({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="flex items-center gap-2 text-secondary">
      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" strokeWidth={1.75} />
      {children}
    </p>
  );
}
