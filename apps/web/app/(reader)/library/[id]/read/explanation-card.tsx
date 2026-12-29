"use client";

import { ArrowLeft, Bookmark, BookmarkCheck, LoaderCircle, X } from "lucide-react";
import Link from "next/link";
import { type CSSProperties, type RefObject, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote } from "@/components/ui";
import { Understanding } from "@/components/understanding";
import {
  ApiError,
  type Explanation,
  explain,
  explainRole,
  hideTerm,
  reportExplanation,
} from "@/lib/api";
import { pageSuffix } from "@/lib/article";
import { findSaved, type Known, type Step, stepTo } from "@/lib/explanations";
import { levelFor } from "@/lib/memory";
import { PROFICIENCY_OPTIONS } from "@/lib/profile-options";
import type { Levels } from "./use-levels";
import type { Anchor, Subject } from "./use-term-hover";

const CARD_WIDTH = 384;
const GAP = 8;
const HEADER_HEIGHT = 56;
const ENOUGH_SPACE = 480;
const LEAST_HEIGHT = 280;

type ExplanationCardProps = Levels & {
  paperId: string;
  subject: Subject;
  articleRef: RefObject<HTMLElement | null>;
  explanations: Known[];
  /** False when the card opened by hovering: the user may still be reading. */
  takeFocus: boolean;
  onExplained: (explanation: Explanation, asked: string) => void;
  onReported: (explanation: Explanation) => void;
  onHidden: (term: string) => void;
  /** Saves a note, at the term if it was opened in the text. Resolves to false if it failed. */
  onSave: (explanation: Explanation, inText: boolean) => Promise<boolean>;
  onGoTo: (position: number) => void;
  onClose: () => void;
};

/** Explains a term. Render it inside the article with a key that changes with the subject. */
export function ExplanationCard(props: ExplanationCardProps) {
  const { paperId, subject, articleRef, explanations, onDepth, onExplained } = props;
  const { profile, explainError } = useSession();
  // Marking a term as understood must not replace the text the user is reading right now.
  const [levelOf] = useState(() => props.levelOf);
  // The first step is the term in the article. The others are prerequisites the user opened.
  const [steps, setSteps] = useState<Step[]>([subject]);
  const [problem, setProblem] = useState<{ code: string; message: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [askedRoles, setAskedRoles] = useState<string[]>([]);
  const [savedIds, setSavedIds] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const step = steps[steps.length - 1];
  const depth = props.chosenDepth ?? levelOf(step.term);
  const isDeeper = props.chosenDepth === null && depth !== levelFor(profile.proficiency);
  const explanation = findSaved(explanations, step.term, depth);
  const saved = props.statuses.find(({ key }) => key === explanation?.concept_key);
  const isLoading = !explanation && !problem;

  // Ask for what is missing. An answer that arrives late is still saved, but not shown
  // if the user has moved on.
  const missing = !explanation;
  useEffect(() => {
    if (!missing) return;
    let current = true;
    setProblem(null);
    explain({ paper_id: paperId, term: step.term, position: step.position, depth }).then(
      (answer) => onExplained(answer, step.term),
      (error) => {
        const message = explainError(error);
        if (current) setProblem({ code: error instanceof ApiError ? error.code : "", message });
      },
    );
    return () => {
      current = false;
    };
    // The functions are left out on purpose: they do not change what is asked.
  }, [missing, paperId, step, depth, attempt]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
    } catch (error) {
      setProblem({ code: "", message: explainError(error) });
    } finally {
      setBusy(false);
    }
  }

  const { cardRef, style } = usePlacement(articleRef, subject.anchor);
  const takeFocus = useRef(props.takeFocus);
  useEffect(() => {
    if (!takeFocus.current) return;
    const before = document.activeElement;
    cardRef.current?.focus({ preventScroll: true });
    return () => {
      const lost = document.activeElement === null || document.activeElement === document.body;
      if (lost && before instanceof HTMLElement) before.focus({ preventScroll: true });
    };
  }, [cardRef]);

  const title = explanation?.term ?? step.term;
  const isSaved = explanation !== undefined && savedIds.includes(explanation.id);

  return (
    <div
      ref={cardRef}
      data-explainer
      role="dialog"
      aria-label={`Explanation of ${title}`}
      tabIndex={-1}
      style={style}
      className="z-20 flex flex-col overflow-hidden border border-line-strong bg-surface font-sans text-body outline-none max-sm:fixed max-sm:!left-0 max-sm:right-0 max-sm:!top-auto max-sm:!bottom-0 max-sm:!max-h-[70vh] max-sm:rounded-t-lg sm:absolute sm:w-96 sm:max-w-full sm:rounded-lg"
    >
      <header className="flex flex-col gap-3 border-b border-line p-4">
        <div className="flex items-start gap-1">
          {steps.length > 1 && (
            <Button
              look="quiet"
              className="-ml-2 !p-1.5"
              aria-label={`Back to ${steps[steps.length - 2].term}`}
              onClick={() => {
                setProblem(null);
                setSteps(steps.slice(0, -1));
              }}
            >
              <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          )}
          <h2 className="line-clamp-3 min-w-0 flex-1 break-words py-0.5 text-title first-letter:uppercase">
            {title}
          </h2>
          <Button
            look="quiet"
            className="!p-1.5"
            aria-label={isSaved ? "Saved to My Notes" : "Save to My Notes"}
            title={isSaved ? "Saved to My Notes" : "Save to My Notes"}
            disabled={!explanation || isSaved || busy}
            onClick={() =>
              run(async () => {
                if (explanation && (await props.onSave(explanation, steps.length === 1))) {
                  setSavedIds([...savedIds, explanation.id]);
                }
              })
            }
          >
            {isSaved ? (
              <BookmarkCheck aria-hidden="true" className="size-4" strokeWidth={1.75} />
            ) : (
              <Bookmark aria-hidden="true" className="size-4" strokeWidth={1.75} />
            )}
          </Button>
          <Button look="quiet" className="!p-1.5" aria-label="Close" onClick={props.onClose}>
            <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
          </Button>
        </div>
        <div
          role="group"
          aria-label="Level"
          className="grid grid-cols-3 rounded-md border border-line bg-background p-1"
        >
          {PROFICIENCY_OPTIONS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={depth === value}
              onClick={() => {
                setProblem(null);
                onDepth(value);
              }}
              className={`rounded border px-2 py-1 text-label ${
                depth === value
                  ? "border-line bg-surface"
                  : "border-transparent text-secondary hover:text-ink"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        {isDeeper && (
          <p className="text-label text-secondary">
            One level deeper, because you marked this as understood.
          </p>
        )}
      </header>

      <div className="flex flex-col gap-4 overflow-y-auto p-4">
        {isLoading && (
          <p role="status" className="flex items-center gap-2 text-secondary">
            <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
            Looking up the meaning...
          </p>
        )}
        {problem && (
          <>
            <ErrorNote>{problem.message}</ErrorNote>
            {problem.code === "CONSENT_REQUIRED" ? (
              <Link href="/settings" className={buttonClass("secondary", "self-start")}>
                Open Settings
              </Link>
            ) : (
              !explanation &&
              problem.code !== "AI_NOT_SET_UP" && (
                <Button
                  look="secondary"
                  className="self-start"
                  onClick={() => setAttempt(attempt + 1)}
                >
                  Try again
                </Button>
              )
            )}
          </>
        )}
        {explanation && (
          <Content
            explanation={explanation}
            steps={steps}
            roleState={busy ? "busy" : askedRoles.includes(explanation.id) ? "asked" : "open"}
            onAskRole={() =>
              run(async () => {
                setProblem(null);
                onExplained(await explainRole(explanation.id), step.term);
                setAskedRoles([...askedRoles, explanation.id]);
              })
            }
            onGoTo={props.onGoTo}
            onOpen={(term) => {
              setProblem(null);
              setSteps(stepTo(steps, term));
            }}
          />
        )}
        {explanation?.concept_key && (
          <section className="flex flex-col gap-2 border-t border-line pt-3">
            <h3 className="text-label text-secondary">How well do you know it?</h3>
            <Understanding
              key={explanation.concept_key}
              conceptKey={explanation.concept_key}
              status={saved?.status ?? "unknown"}
              needsReview={saved?.needs_review ?? false}
              onChanged={(status) => props.onStatus(explanation.concept_key!, status)}
            />
          </section>
        )}
        {explanation && (
          <footer className="flex flex-col gap-2 border-t border-line pt-3 text-label text-secondary">
            <p>
              Written by AI ({explanation.model.split("/").at(-1)}), so it can be wrong.
              {explanation.role && " Only “In this paper” is based on the paper."}
            </p>
            <div className="flex flex-wrap gap-x-4 gap-y-1">
              <button
                type="button"
                disabled={busy}
                className="underline hover:text-ink"
                onClick={() =>
                  run(async () => {
                    await reportExplanation(explanation.id);
                    props.onReported(explanation);
                  })
                }
              >
                This is wrong, write a new one
              </button>
              {steps.length === 1 && subject.position !== null && !subject.passage && (
                <button
                  type="button"
                  disabled={busy}
                  className="underline hover:text-ink"
                  onClick={() =>
                    run(async () => {
                      await hideTerm(paperId, step.term);
                      props.onHidden(step.term);
                    })
                  }
                >
                  Do not mark this term
                </button>
              )}
            </div>
          </footer>
        )}
      </div>
    </div>
  );
}

type ContentProps = {
  explanation: Explanation;
  steps: Step[];
  roleState: "open" | "busy" | "asked";
  onAskRole: () => void;
  onGoTo: (position: number) => void;
  onOpen: (term: string) => void;
};

function Content({ explanation, steps, roleState, onAskRole, onGoTo, onOpen }: ContentProps) {
  const { definition, role, example, prerequisites, evidence } = explanation;
  return (
    <>
      <p className="break-words">{definition}</p>
      <div className="rounded-md border border-line bg-background p-3">
        <h3 className="text-label text-secondary">In this paper</h3>
        {role || roleState === "asked" ? (
          <p className="mt-1 break-words">
            {role || "The paper does not say enough about this to explain its role."}
          </p>
        ) : (
          <Button
            look="secondary"
            busy={roleState === "busy"}
            onClick={onAskRole}
            className="mt-2 !px-3 !py-1.5 !text-label"
          >
            What does it do in this paper?
          </Button>
        )}
        {evidence.length > 0 && (
          <p className="mt-2 flex flex-wrap items-center gap-1.5 text-label text-secondary">
            Sources:
            {evidence.map((source) => (
              <button
                key={source.position}
                type="button"
                title={source.quote}
                onClick={() => onGoTo(source.position)}
                className="max-w-full truncate rounded bg-highlight px-2 py-1 text-ink hover:bg-line"
              >
                {source.section || "Beginning"}
                {pageSuffix(source.page)}
              </button>
            ))}
          </p>
        )}
      </div>
      {example && (
        <details className="rounded-md border border-line px-3 py-2">
          <summary className="cursor-pointer text-label">Simple example</summary>
          <p className="mt-2 break-words">{example}</p>
          <p className="mt-1 text-label text-secondary">Made up by AI, not from the paper.</p>
        </details>
      )}
      {prerequisites.length > 0 && (
        <div>
          <h3 className="text-label text-secondary">Good to know first</h3>
          <ul className="mt-2 flex flex-wrap gap-1.5">
            {prerequisites.map(({ term, reason }) => (
              <li key={term} className="max-w-full">
                <button
                  type="button"
                  title={reason}
                  disabled={stepTo(steps, term) === steps}
                  onClick={() => onOpen(term)}
                  className="max-w-full truncate rounded bg-highlight px-2 py-1 text-label hover:bg-line disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {term}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

/**
 * Below the term, or above it if there is more space. A long explanation scrolls inside the
 * card, so it never runs off the screen. On phones, CSS puts the card at the bottom.
 */
function usePlacement(articleRef: RefObject<HTMLElement | null>, anchor: Anchor) {
  const cardRef = useRef<HTMLDivElement>(null);
  const [style, setStyle] = useState<CSSProperties>({});

  useLayoutEffect(() => {
    if (!articleRef.current) return;
    const box = articleRef.current.getBoundingClientRect();
    const below = window.innerHeight - (box.top + anchor.bottom) - 2 * GAP;
    const above = box.top + anchor.top - HEADER_HEIGHT - 2 * GAP;
    const left = Math.max(0, Math.min(anchor.left, box.width - CARD_WIDTH));
    if (below >= ENOUGH_SPACE || below >= above) {
      setStyle({ left, top: anchor.bottom + GAP, maxHeight: Math.max(below, LEAST_HEIGHT) });
    } else {
      setStyle({ left, bottom: box.height - anchor.top + GAP, maxHeight: above });
    }
  }, [articleRef, anchor]);

  return { cardRef, style };
}
