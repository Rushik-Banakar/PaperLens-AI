"use client";

import {
  ArrowUp,
  Bookmark,
  BookmarkCheck,
  BookOpen,
  Calculator,
  Eye,
  LoaderCircle,
  Sigma,
  Split,
  X,
} from "lucide-react";
import Link from "next/link";
import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Formula, MathText } from "@/components/math";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote, INPUT } from "@/components/ui";
import {
  ApiError,
  type ArticleBlock,
  type EquationDerivation,
  type EquationExplanation,
  type EquationPart,
  type EquationPartName,
  type EquationPlace,
  getEquation,
  writeEquationPart,
} from "@/lib/api";
import { describePlace } from "@/lib/chat";
import { equationAsNote, equationName } from "@/lib/equations";
import { ExampleForm } from "./equation-example";

type EquationPanelProps = {
  paperId: string;
  block: ArticleBlock;
  /** The section that the equation is in. */
  section: string;
  /** False while the assistant is still writing another answer. */
  canAsk: boolean;
  onAsk: (question: string) => void;
  onOpenConcept: (name: string) => void;
  onGoTo: (position: number) => void;
  onSave: (text: string) => Promise<boolean>;
  onClose: () => void;
};

type Problem = { part: EquationPartName; code: string; message: string };

/** Explains one equation. Render it with a key that changes with the equation. */
export function EquationPanel(props: EquationPanelProps) {
  const { paperId, block, section, onGoTo, onClose } = props;
  const { explainError } = useSession();
  const [parts, setParts] = useState<EquationPart[]>([]);
  const [writing, setWriting] = useState<EquationPartName | null>("explanation");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isSimple, setIsSimple] = useState(false);
  const [savedParts, setSavedParts] = useState<EquationPart[] | null>(null);
  const [question, setQuestion] = useState("");
  const name = equationName(block);

  const explanation = parts.find((part) => part.part === "explanation");
  const derivation = parts.find((part) => part.part === "derivation");
  const example = parts.find((part) => part.part === "example");

  const write = useCallback(
    async (part: EquationPartName, replace = false) => {
      setWriting(part);
      setProblem(null);
      try {
        const written = await writeEquationPart(paperId, block.position, part, replace);
        // A new explanation also removes the other parts on the server.
        setParts((all) =>
          part === "explanation" ? [written] : [...all.filter((old) => old.part !== part), written],
        );
      } catch (error) {
        const code = error instanceof ApiError ? error.code : "";
        setProblem({ part, code, message: explainError(error) });
      } finally {
        setWriting(null);
      }
    },
    [paperId, block.position, explainError],
  );

  // Show what was saved before. If there is nothing yet, ask the AI.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    getEquation(paperId, block.position).then(
      ({ parts: saved }) => {
        setParts(saved);
        if (saved.some(({ part }) => part === "explanation")) setWriting(null);
        else void write("explanation");
      },
      (error) => {
        setProblem({ part: "explanation", code: "", message: explainError(error) });
        setWriting(null);
      },
    );
  }, [paperId, block.position, write, explainError]);

  async function open(part: "derivation" | "example") {
    if (!parts.some((saved) => saved.part === part)) await write(part);
    document.getElementById(`equation-${part}`)?.scrollIntoView({ block: "start" });
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    if (question.trim() && props.canAsk) props.onAsk(question.trim());
  }

  const state = (part: EquationPartName, waiting: string) => (
    <PartState
      waiting={writing === part ? waiting : ""}
      problem={problem?.part === part ? problem : null}
      onRetry={() => write(part)}
    />
  );
  const isSaved = savedParts === parts;
  const canUseFormula = explanation && explanation.content.latex !== "";

  return (
    <>
      <button
        type="button"
        aria-label="Close equation explorer"
        onClick={onClose}
        className="fixed inset-0 z-20 bg-ink/40 xl:hidden"
      />
      <aside
        aria-label="Equation Explorer"
        className="fixed inset-y-0 right-0 z-30 flex h-dvh w-[480px] max-w-[94vw] shrink-0 flex-col border-l border-line bg-surface xl:sticky xl:top-0 xl:z-auto 2xl:w-[560px]"
      >
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-line px-4">
          <Sigma aria-hidden="true" className="size-4 text-accent" strokeWidth={1.75} />
          <h2 className="whitespace-nowrap text-title">Equation Explorer</h2>
          <span className="truncate rounded border border-line bg-background px-2 py-0.5 font-mono text-label text-secondary">
            {name}
          </span>
          <Button
            look="quiet"
            className="ml-auto !px-2"
            aria-label="Close equation explorer"
            onClick={onClose}
          >
            <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
          </Button>
        </header>

        <div className="flex shrink-0 flex-wrap gap-2 border-b border-line bg-background p-4">
          <Action icon={Eye} onClick={() => onGoTo(block.position)}>
            View in article
          </Action>
          <Action
            icon={BookOpen}
            pressed={isSimple}
            disabled={!explanation?.content.simple}
            onClick={() => setIsSimple(!isSimple)}
          >
            Explain more simply
          </Action>
          <Action
            icon={Split}
            disabled={!canUseFormula || writing !== null}
            onClick={() => open("derivation")}
          >
            Show derivation
          </Action>
          <Action
            icon={Calculator}
            disabled={!canUseFormula || writing !== null}
            onClick={() => open("example")}
          >
            Worked example
          </Action>
          <Action
            icon={isSaved ? BookmarkCheck : Bookmark}
            disabled={!explanation || isSaved || writing !== null}
            onClick={async () => {
              if (!explanation) return;
              const contents = {
                explanation: explanation.content,
                derivation: derivation?.content,
                example: example?.content,
              };
              if (await props.onSave(equationAsNote(block, contents, shortName(explanation.model)))) {
                setSavedParts(parts);
              }
            }}
          >
            {isSaved ? "Saved to notes" : "Save to notes"}
          </Action>
        </div>

        <div className="flex-1 overflow-y-auto">
          <Section title="Original equation" badge="From the paper">
            <figure className="rounded-lg border border-line bg-background p-4">
              <Original paperId={paperId} block={block} />
              <figcaption className="mt-3 flex justify-between gap-4 border-t border-line pt-3 text-label text-secondary">
                <span className="min-w-0 truncate">{section || "Text"}</span>
                <span className="shrink-0">Page {block.page}</span>
              </figcaption>
            </figure>
          </Section>

          {(writing === "explanation" || problem?.part === "explanation") && (
            <Section title="Explanation" badge="Written by AI">
              {state("explanation", "Reading the equation and the text around it...")}
            </Section>
          )}

          {explanation && writing !== "explanation" && (
            <>
              <Explained
                content={explanation.content}
                isSimple={isSimple}
                onGoTo={onGoTo}
                derivation={
                  (derivation || writing === "derivation" || problem?.part === "derivation") && (
                    <Section id="equation-derivation" title="Derivation" badge="Written by AI">
                      {state("derivation", "Working out the steps...")}
                      {derivation && <Derived content={derivation.content} onGoTo={onGoTo} />}
                    </Section>
                  )
                }
              />

              {canUseFormula && (
                <Section
                  id="equation-example"
                  title="Worked numerical example"
                  badge="Calculated by PaperLens"
                  isGreen
                >
                  {example ? (
                    <ExampleForm
                      key={example.created_at}
                      paperId={paperId}
                      position={block.position}
                      example={example.content}
                    />
                  ) : (
                    writing !== "example" &&
                    problem?.part !== "example" && (
                      <>
                        <p className="mb-3 text-secondary">
                          See the equation at work with a few small numbers. The AI only chooses the
                          numbers and steps. Our own calculator computes the results.
                        </p>
                        <Button
                          look="secondary"
                          disabled={writing !== null}
                          onClick={() => write("example")}
                        >
                          Make an example
                        </Button>
                      </>
                    )
                  )}
                  {state("example", "Preparing small numbers and calculating...")}
                </Section>
              )}

              {explanation.content.prerequisites.length > 0 && (
                <Section title="Good to know first">
                  <ul className="flex flex-wrap gap-2">
                    {explanation.content.prerequisites.map((concept) => (
                      <li key={concept}>
                        <button
                          type="button"
                          onClick={() => props.onOpenConcept(concept)}
                          className="rounded bg-highlight px-3 py-1 text-left text-label hover:bg-line"
                        >
                          {concept}
                        </button>
                      </li>
                    ))}
                  </ul>
                </Section>
              )}

              <Section title={`Ask a question about this equation`}>
                <form onSubmit={ask} className="flex gap-2">
                  <input
                    aria-label="Your question"
                    value={question}
                    maxLength={1000}
                    placeholder="What happens if one of the values gets very large?"
                    onChange={({ target }) => setQuestion(target.value)}
                    className={INPUT}
                  />
                  <Button type="submit" disabled={!question.trim() || !props.canAsk}>
                    Ask
                    <ArrowUp aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  </Button>
                </form>
                <p className="mt-2 text-label text-secondary">The answer opens in the assistant.</p>
              </Section>

              <footer className="flex flex-wrap gap-x-4 gap-y-1 px-5 py-4 text-label text-secondary">
                <p>
                  Written by AI ({shortName(explanation.model)}), so it can be wrong.
                  {explanation.is_outdated && " Made with an older version of our instructions."}
                </p>
                <button
                  type="button"
                  disabled={writing !== null}
                  onClick={() => write("explanation", true)}
                  className="underline hover:text-ink disabled:opacity-60"
                >
                  Write a new one
                </button>
              </footer>
            </>
          )}
        </div>
      </aside>
    </>
  );
}

const shortName = (model: string) => model.split("/").at(-1) ?? model;

type ExplainedProps = {
  content: EquationExplanation;
  isSimple: boolean;
  derivation: ReactNode;
  onGoTo: (position: number) => void;
};

function Explained({ content, isSimple, derivation, onGoTo }: ExplainedProps) {
  const { latex, unreadable, from_picture, symbols, steps } = content;
  return (
    <>
      <Section title="How the AI read it" badge="Written by AI">
        {latex && (
          <div className="overflow-x-auto overflow-y-hidden py-1">
            <Formula latex={latex} display />
          </div>
        )}
        <p className="mt-2 text-small text-secondary">
          {latex
            ? "Compare it with the original above. If they differ, do not trust the rest."
            : "The AI could not read this equation. Use the original above."}
          {!from_picture &&
            " It could only use the text of the PDF, not the picture, so mistakes are more likely."}
        </p>
        {unreadable && (
          <p className="mt-2 text-small">
            <span className="font-medium">Not sure about: </span>
            <MathText>{unreadable}</MathText>
          </p>
        )}
      </Section>

      <Section title="What it calculates" badge="Written by AI">
        <p>
          <MathText>{content.summary}</MathText>
        </p>
        {isSimple && (
          <p className="mt-3 rounded-lg bg-highlight p-3">
            <span className="font-medium">In simple words: </span>
            <MathText>{content.simple}</MathText>
          </p>
        )}
      </Section>

      {symbols.length > 0 && (
        <Section title="Symbols">
          <div className="overflow-x-auto rounded-lg border border-line">
            <table className="w-full text-left text-small">
              <thead className="bg-background text-label text-secondary">
                <tr>
                  {["Symbol", "Meaning", "Size", "In the paper"].map((title) => (
                    <th key={title} scope="col" className="px-3 py-2 font-medium">
                      {title}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {symbols.map((symbol) => (
                  <tr key={symbol.latex} className="border-t border-line align-baseline">
                    <th scope="row" className="px-3 py-2 font-normal">
                      <Formula latex={symbol.latex} />
                    </th>
                    <td className="px-3 py-2">
                      <MathText>{symbol.meaning}</MathText>
                      {symbol.value && <span className="font-medium"> = {symbol.value}</span>}
                    </td>
                    <td className="px-3 py-2">
                      <MathText>{symbol.size}</MathText>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <PlaceLink place={symbol.place} onGoTo={onGoTo} missing="Not explained" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}

      {content.intuition && (
        <Section title="Why it has this form" badge="Written by AI">
          <p>
            <MathText>{content.intuition}</MathText>
          </p>
        </Section>
      )}

      {derivation}

      {steps.length > 0 && (
        <Section title="Step by step" badge="Written by AI">
          <ol className="flex flex-col gap-2">
            {steps.map((step, index) => (
              <li key={index} className="flex gap-3 rounded-lg border border-line bg-background p-3">
                <span aria-hidden="true" className="font-mono text-label leading-[22px] text-secondary">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <p className="min-w-0">
                  <span className="font-medium">
                    <MathText>{step.title}</MathText>:{" "}
                  </span>
                  <MathText>{step.text}</MathText>
                </p>
              </li>
            ))}
          </ol>
        </Section>
      )}
    </>
  );
}

type DerivedProps = { content: EquationDerivation; onGoTo: (position: number) => void };

function Derived({ content, onGoTo }: DerivedProps) {
  const { kind, note, assumptions, steps, skipped } = content;
  return (
    <div className="flex flex-col gap-4">
      <p>
        {kind === "definition" && (
          <span className="font-medium">
            The authors chose this equation. It is a definition, so it cannot be derived.{" "}
          </span>
        )}
        <MathText>{note}</MathText>
      </p>
      {assumptions.length > 0 && (
        <div>
          <h4 className="font-medium">Assumptions</h4>
          <ul className="mt-1 list-disc pl-5">
            {assumptions.map((text, index) => (
              <li key={index}>
                <MathText>{text}</MathText>
              </li>
            ))}
          </ul>
        </div>
      )}
      {steps.length > 0 && (
        <div>
          <h4 className="font-medium">
            {kind === "definition" ? "What follows from it" : "Steps"}
          </h4>
          <ol className="mt-2 flex flex-col gap-2">
            {steps.map((step, index) => (
              <li key={index} className="rounded-lg border border-line bg-background p-3">
                <div className="overflow-x-auto overflow-y-hidden">
                  <Formula latex={step.latex} display />
                </div>
                <p className="mt-1 text-small">
                  <MathText>{step.reason}</MathText>
                </p>
                <p className="mt-1 text-label text-secondary">
                  {step.place && "Related text: "}
                  <PlaceLink place={step.place} onGoTo={onGoTo} missing="Added by the AI" />
                </p>
              </li>
            ))}
          </ol>
        </div>
      )}
      {skipped && (
        <p className="text-small">
          <span className="font-medium">Left out: </span>
          <MathText>{skipped}</MathText>
        </p>
      )}
      <p className="text-small text-secondary">This is not a proof by the authors.</p>
    </div>
  );
}

function PlaceLink(props: {
  place: EquationPlace | null;
  missing: string;
  onGoTo: (position: number) => void;
}) {
  const { place, missing, onGoTo } = props;
  if (!place) return <span className="text-secondary">{missing}</span>;
  return (
    <button
      type="button"
      onClick={() => onGoTo(place.position)}
      className="text-left text-label text-accent underline hover:text-ink"
    >
      {describePlace(place)}
    </button>
  );
}

function Original({ paperId, block }: { paperId: string; block: ArticleBlock }) {
  if (!block.picture) return <p className="break-words font-mono text-small">{block.text}</p>;
  return (
    <img
      src={`/api/v1/papers/${paperId}/pictures/${block.position}`}
      alt={block.text}
      width={block.picture.width}
      height={block.picture.height}
      style={{ width: block.picture.width * 0.6 }}
      className="mx-auto h-auto max-w-full mix-blend-multiply"
    />
  );
}

type PartStateProps = { waiting: string; problem: Problem | null; onRetry: () => void };

function PartState({ waiting, problem, onRetry }: PartStateProps) {
  if (waiting) {
    return (
      <p role="status" className="flex items-center gap-2 text-secondary">
        <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
        {waiting}
      </p>
    );
  }
  if (!problem) return null;
  return (
    <div className="flex flex-col items-start gap-3">
      <ErrorNote>{problem.message}</ErrorNote>
      {problem.code === "CONSENT_REQUIRED" ? (
        <Link href="/settings" className={buttonClass("secondary")}>
          Open Settings
        </Link>
      ) : (
        problem.code !== "AI_NOT_SET_UP" && (
          <Button look="secondary" onClick={onRetry}>
            Try again
          </Button>
        )
      )}
    </div>
  );
}

type SectionProps = {
  id?: string;
  title: string;
  badge?: string;
  isGreen?: boolean;
  children: ReactNode;
};

function Section({ id, title, badge, isGreen = false, children }: SectionProps) {
  return (
    <section id={id} className="border-b border-line p-5">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="font-medium">{title}</h3>
        {badge && (
          <span
            className={`shrink-0 rounded px-2 py-0.5 text-label ${
              isGreen ? "bg-success-soft text-success" : "bg-highlight text-accent"
            }`}
          >
            {badge}
          </span>
        )}
      </div>
      {children}
    </section>
  );
}

type ActionProps = {
  icon: typeof Eye;
  pressed?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
};

function Action({ icon: Icon, pressed, disabled, onClick, children }: ActionProps) {
  return (
    <Button
      look="secondary"
      aria-pressed={pressed}
      disabled={disabled}
      onClick={onClick}
      className={`!gap-1.5 !px-2.5 !py-1 !text-label ${pressed ? "!border-accent !bg-highlight" : ""}`}
    >
      <Icon aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
      {children}
    </Button>
  );
}
