"use client";

import { ArrowUp, ArrowUpRight, Bookmark, BookmarkCheck, ScanEye } from "lucide-react";
import Link from "next/link";
import { type FormEvent, type MouseEvent, useEffect, useRef, useState } from "react";
import { type Problem, Progress, Section, shortModelName } from "@/components/explorer";
import { MathText } from "@/components/math";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote, INPUT } from "@/components/ui";
import {
  analyzeFigure,
  ApiError,
  askAboutFigure,
  createNote,
  type EquationPlace,
  type Explanation,
  type Figure,
  type FigureAnalysis,
  type FigureContent,
  getConcepts,
  getFigure,
} from "@/lib/api";
import { describePlace } from "@/lib/chat";
import { asNote, type Known, remember } from "@/lib/explanations";
import { figureAsNote, figureName, PART_TITLES } from "@/lib/figures";
import { ExplanationCard } from "../read/explanation-card";
import { useLevels } from "../read/use-levels";
import { anchorOf, type Subject } from "../read/use-term-hover";

const LOOKING = "Looking at it... The free plan can make this take up to a minute.";
const NOTHING: FigureContent = { mentions: [], analysis: null, questions: [] };

type FigureDetailsProps = { paperId: string; figure: Figure; className: string };

/** Everything about one figure. Render it with a key that changes with the figure. */
export function FigureDetails({ paperId, figure, className }: FigureDetailsProps) {
  const { explainError } = useSession();
  const [content, setContent] = useState<FigureContent | null>(null);
  const [isLooking, setIsLooking] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [asking, setAsking] = useState(""); // The question that is being answered.
  const [question, setQuestion] = useState("");
  const [askProblem, setAskProblem] = useState<Problem | null>(null);
  const [saved, setSaved] = useState<FigureContent | null>(null); // What the last note contains.
  const [saveProblem, setSaveProblem] = useState("");
  const { mentions, analysis, questions } = content ?? NOTHING;
  const name = figureName(figure);
  const what = figure.kind === "table" ? "table" : "figure";

  const toProblem = (error: unknown): Problem => ({
    code: error instanceof ApiError ? error.code : "",
    message: explainError(error),
  });

  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let current = true;
    getFigure(paperId, figure.position).then(
      (found) => current && setContent(found),
      (error) => current && setProblem(toProblem(error)),
    );
    return () => {
      current = false;
    };
    // "toProblem" does not change what is loaded.
  }, [paperId, figure.position, attempt]);

  async function look(replace: boolean) {
    setIsLooking(true);
    setProblem(null);
    try {
      const written = await analyzeFigure(paperId, figure.position, replace);
      setContent((now) => ({ ...(now ?? NOTHING), analysis: written }));
    } catch (error) {
      setProblem(toProblem(error));
    } finally {
      setIsLooking(false);
    }
  }

  async function ask(text: string) {
    setAsking(text);
    setAskProblem(null);
    setQuestion("");
    try {
      const answered = await askAboutFigure(paperId, figure.position, text);
      setContent((now) => ({
        ...(now ?? NOTHING),
        questions: [...(now ?? NOTHING).questions, answered],
      }));
    } catch (error) {
      setAskProblem(toProblem(error));
      setQuestion((now) => now || text);
    } finally {
      setAsking("");
    }
  }

  async function save() {
    if (!analysis || !content) return;
    setSaveProblem("");
    try {
      const model = shortModelName(analysis.model);
      const body = figureAsNote(figure, analysis.content, questions, model);
      await createNote({ paper_id: paperId, kind: "note", body });
      setSaved(content);
    } catch (error) {
      setSaveProblem(explainError(error));
    }
  }

  const isSaved = saved !== null && saved === content;
  return (
    <div className={`min-w-0 bg-surface ${className}`}>
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
        <h2 className="mr-auto text-title">{name}</h2>
        {analysis && (
          <Button
            look="secondary"
            className="!px-2.5 !py-1 !text-label"
            disabled={isSaved || isLooking}
            onClick={save}
          >
            {isSaved ? (
              <BookmarkCheck aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            ) : (
              <Bookmark aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            )}
            {isSaved ? "Saved to notes" : "Save to notes"}
          </Button>
        )}
        {saveProblem && <ErrorNote>{saveProblem}</ErrorNote>}
      </div>

      {(isLooking || problem) && (
        <Section title="Explanation" badge="Written by AI">
          <Progress
            waiting={isLooking ? LOOKING : ""}
            problem={problem}
            onRetry={() => {
              if (content) return void look(analysis !== null);
              setProblem(null);
              setAttempt(attempt + 1);
            }}
          />
        </Section>
      )}

      {content && !analysis && !isLooking && !problem && (
        <Section title={`Understand this ${what}`}>
          <p className="mb-4 text-secondary">
            The AI looks at the picture and reads the parts of the paper that mention it. The
            picture and these parts are sent to a free AI provider.
          </p>
          <Button onClick={() => look(false)}>
            <ScanEye aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Explain this {what}
          </Button>
        </Section>
      )}

      {analysis && !isLooking && (
        <Explained
          paperId={paperId}
          analysis={analysis}
          what={what}
          onLookAgain={() => look(true)}
        />
      )}

      {mentions.length > 0 && (
        <Section title="Where the paper talks about it" badge="From the paper">
          <ul className="flex flex-col gap-3">
            {mentions.map((mention) => (
              <li key={mention.position} className="border-l-2 border-line pl-3">
                <p className="line-clamp-4 break-words font-serif">{mention.text}</p>
                <PlaceLink paperId={paperId} place={mention} />
              </li>
            ))}
          </ul>
        </Section>
      )}

      {content && (
        <Section title={`Ask about this ${what}`}>
          <ol aria-live="polite" className="flex flex-col gap-4">
            {questions.map(({ id, question: asked, answer }) => (
              <li key={id}>
                <p className="font-medium">{asked}</p>
                {!answer.from_picture && (
                  <p className="my-2 rounded-md bg-highlight px-3 py-2 text-small">
                    The AI could not see the picture for this answer, so do not rely on it for
                    anything that one has to see.{" "}
                    <button
                      type="button"
                      disabled={asking !== "" || isLooking}
                      onClick={() => ask(asked)}
                      className="font-medium underline hover:text-accent disabled:opacity-60"
                    >
                      Ask again
                    </button>
                  </p>
                )}
                <p className="mt-1">
                  <MathText>{answer.text}</MathText>
                </p>
                {answer.is_confirmed === false && <CheckNumbers what={what} />}
                {answer.places.length > 0 && (
                  <p className="mt-1 flex flex-wrap gap-x-3">
                    {answer.places.map((place) => (
                      <PlaceLink key={place.position} paperId={paperId} place={place} />
                    ))}
                  </p>
                )}
              </li>
            ))}
            {asking && (
              <li>
                <p className="font-medium">{asking}</p>
                <div className="mt-1">
                  <Progress waiting={LOOKING} problem={null} onRetry={() => {}} />
                </div>
              </li>
            )}
          </ol>
          <div className={questions.length > 0 || asking ? "mt-4" : ""}>
            {askProblem && (
              <div className="mb-3">
                <Progress
                  waiting=""
                  problem={askProblem}
                  onRetry={() => question.trim() && ask(question.trim())}
                />
              </div>
            )}
            <form
              onSubmit={(event: FormEvent) => {
                event.preventDefault();
                if (question.trim() && !asking && !isLooking) void ask(question.trim());
              }}
              className="flex gap-2"
            >
              <input
                aria-label="Your question"
                value={question}
                maxLength={1000}
                placeholder={
                  figure.kind === "table" ? "Which row is the best?" : "What do the arrows mean?"
                }
                onChange={({ target }) => setQuestion(target.value)}
                className={INPUT}
              />
              <Button
                type="submit"
                disabled={!question.trim() || asking !== "" || isLooking}
              >
                Ask
                <ArrowUp aria-hidden="true" className="size-4" strokeWidth={1.75} />
              </Button>
            </form>
            <p className="mt-2 text-label text-secondary">AI can be wrong. Check the original.</p>
          </div>
        </Section>
      )}
    </div>
  );
}

type ExplainedProps = {
  paperId: string;
  analysis: FigureAnalysisResponse;
  what: string;
  onLookAgain: () => void;
};
type FigureAnalysisResponse = NonNullable<FigureContent["analysis"]>;

function Explained({ paperId, analysis, what, onLookAgain }: ExplainedProps) {
  const { equations, model, is_outdated } = analysis;
  const content: FigureAnalysis = analysis.content;
  return (
    <>
      {!content.from_picture && (
        <div className="border-b border-line bg-highlight p-5">
          <p className="font-medium">The AI has not seen this picture</p>
          <p className="mt-1">
            The free model that can see was not available. This explanation is based only on the
            caption and the text of the paper.
          </p>
          <Button look="secondary" className="mt-3" onClick={onLookAgain}>
            <ScanEye aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Try again with the picture
          </Button>
        </div>
      )}

      <Section title="Overview" badge="Written by AI">
        <p>
          <MathText>{content.overview}</MathText>
        </p>
        {content.purpose && (
          <p className="mt-2">
            <span className="font-medium">Why it is there: </span>
            <MathText>{content.purpose}</MathText>
          </p>
        )}
        {content.unreadable && (
          <p className="mt-2 text-small">
            <span className="font-medium">The AI could not read: </span>
            <MathText>{content.unreadable}</MathText>
          </p>
        )}
      </Section>

      {content.how_to_read && (
        <Section title="How to read it" badge="Written by AI">
          <p>
            <MathText>{content.how_to_read}</MathText>
          </p>
        </Section>
      )}

      {content.parts.length > 0 && (
        <Section title={PART_TITLES[content.kind]} badge="Written by AI">
          <dl className="overflow-hidden rounded-lg border border-line">
            {content.parts.map(({ name, role, place }) => (
              <div key={name} className="border-line p-3 not-first:border-t">
                <dt className="flex flex-wrap justify-between gap-x-3">
                  <span className="min-w-0 break-words font-medium">
                    <MathText>{name}</MathText>
                  </span>
                  {place && <PlaceLink paperId={paperId} place={place} />}
                </dt>
                <dd className="mt-0.5 text-secondary">
                  <MathText>{role}</MathText>
                </dd>
              </div>
            ))}
          </dl>
        </Section>
      )}

      {content.findings.length > 0 && (
        <Section title="What you can learn from it" badge="Written by AI">
          <ul className="flex list-disc flex-col gap-2 pl-5">
            {content.findings.map(({ text, is_confirmed }) => (
              <li key={text}>
                <MathText>{text}</MathText>
                {is_confirmed === false && <CheckNumbers what={what} />}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {equations.length > 0 && (
        <Section title="Equations in the same sections" badge="From the paper">
          <ul className="flex flex-col gap-2">
            {equations.map((equation) => (
              <li key={equation.position}>
                <Link
                  href={`/library/${paperId}/read#block-${equation.position}`}
                  className={buttonClass("secondary", "!px-3 !py-1 !text-label")}
                >
                  {equation.number ? `Equation (${equation.number})` : "Equation"} ·{" "}
                  {describePlace(equation)}
                  <ArrowUpRight aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {content.concepts.length > 0 && <Concepts paperId={paperId} names={content.concepts} />}

      <p className="flex flex-wrap gap-x-4 gap-y-1 border-b border-line px-5 py-4 text-label text-secondary">
        <span>
          Written by AI ({shortModelName(model)}), so it can be wrong.
          {is_outdated && " Made with an older version of our instructions."}
        </span>
        <button type="button" onClick={onLookAgain} className="underline hover:text-ink">
          Write a new one
        </button>
      </p>
    </>
  );
}

/** Concepts to know first. Each opens the same card as a term in the reader. */
function Concepts({ paperId, names }: { paperId: string; names: string[] }) {
  const container = useRef<HTMLDivElement>(null);
  const [subject, setSubject] = useState<Subject | null>(null);
  const [levels, setStatuses] = useLevels([]);
  const [explanations, setExplanations] = useState<Known[]>([]);

  useEffect(() => {
    // Without the saved ones, the card asks the server, which also returns saved ones.
    getConcepts(paperId).then(
      ({ explanations: saved, statuses }) => {
        setExplanations(saved);
        setStatuses(statuses);
      },
      () => {},
    );
  }, [paperId, setStatuses]);

  useEffect(() => {
    if (!subject) return;
    const onKeyDown = (event: KeyboardEvent) => event.key === "Escape" && setSubject(null);
    const onPointerDown = (event: PointerEvent) => {
      if (!(event.target as Element).closest("[data-explainer]")) setSubject(null);
    };
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [subject]);

  function open(event: MouseEvent<HTMLButtonElement>, term: string) {
    if (!container.current) return;
    const anchor = anchorOf(container.current, event.currentTarget.getBoundingClientRect());
    setSubject({ term, position: null, anchor });
  }

  async function saveAsNote(explanation: Explanation): Promise<boolean> {
    try {
      await createNote({ paper_id: paperId, kind: "note", body: asNote(explanation) });
      return true;
    } catch {
      return false;
    }
  }

  return (
    <Section title="Good to know first">
      <div ref={container} className="relative">
        <ul className="flex flex-wrap gap-2">
          {names.map((concept) => (
            <li key={concept}>
              <button
                type="button"
                onClick={(event) => open(event, concept)}
                className="rounded bg-highlight px-3 py-1 text-left text-label hover:bg-line"
              >
                {concept}
              </button>
            </li>
          ))}
        </ul>
        {subject && (
          <ExplanationCard
            key={subject.term}
            paperId={paperId}
            subject={subject}
            articleRef={container}
            {...levels}
            explanations={explanations}
            takeFocus
            onExplained={(explanation, asked) =>
              setExplanations((all) => remember(all, explanation, asked))
            }
            onReported={(old) => setExplanations((all) => all.filter(({ id }) => id !== old.id))}
            onHidden={() => {}}
            onSave={saveAsNote}
            onGoTo={(position) =>
              window.location.assign(`/library/${paperId}/read#block-${position}`)
            }
            onClose={() => setSubject(null)}
          />
        )}
      </div>
    </Section>
  );
}

function CheckNumbers({ what }: { what: string }) {
  return (
    <span className="mt-0.5 block text-label text-secondary">
      Not every number here is in the text of the paper. Check it in the {what}.
    </span>
  );
}

function PlaceLink({ paperId, place }: { paperId: string; place: EquationPlace }) {
  return (
    <Link
      href={`/library/${paperId}/read#block-${place.position}`}
      className="text-label text-accent underline hover:text-ink"
    >
      {describePlace(place)}
    </Link>
  );
}
