"use client";

import {
  Bookmark,
  BookmarkCheck,
  CircleAlert,
  CircleCheck,
  CodeXml,
  LoaderCircle,
} from "lucide-react";
import { type ReactNode, useState } from "react";
import { type Problem, Progress, Section, shortModelName } from "@/components/explorer";
import { MathText } from "@/components/math";
import { PlaceLink } from "@/components/place-link";
import { useSession } from "@/components/session";
import { Button, ErrorNote } from "@/components/ui";
import { type CodeGuidePart, type CodeStep, createNote, type Statement } from "@/lib/api";
import { asFile, fileName, guideAsNote, STAGES } from "@/lib/code";
import { AI_REQUESTS_PER_DAY } from "@/lib/demo";
import { GoodToKnow } from "../read/good-to-know";
import { Code, CodeButtons } from "./code-block";
import type { Writing } from "./use-guide-writer";

type GuideProps = {
  paperId: string;
  paperTitle: string;
  step: CodeStep;
  number: number;
  guide: CodeGuidePart | undefined;
  /** Set while the agent writes this guide. */
  writing: Writing | null;
  /** True while it writes another one. */
  isBusy: boolean;
  problem: Problem | null;
  onWrite: (replace: boolean) => void;
  onStop: () => void;
};

/** One step of the roadmap. Render it with a key that changes with the step. */
export function Guide(props: GuideProps) {
  const { paperId, step, number, guide, writing, isBusy, problem, onWrite, onStop } = props;
  return (
    <div className="bg-surface">
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
        <h2 className="mr-auto min-w-0 break-words text-title">
          <span className="mr-2 font-mono text-small font-normal text-secondary">
            {String(number).padStart(2, "0")}
          </span>
          {step.title}
        </h2>
        {guide && !writing && <SaveButton key={guide.created_at} {...props} guide={guide} />}
      </div>

      {problem && !writing && (
        <Section title="This did not work">
          <Progress waiting="" problem={problem} onRetry={() => onWrite(guide !== undefined)} />
        </Section>
      )}

      {writing ? (
        <LiveWriting writing={writing} paperId={paperId} onStop={onStop} />
      ) : guide ? (
        <Written {...props} guide={guide} />
      ) : (
        !problem && (
          <Section title="What you will build">
            <p>
              {step.text ||
                "You added this step yourself. The AI will look for it in the paper and tell you if the paper does not describe it."}
            </p>
            <Places paperId={paperId} statement={step} />
            <p className="my-4 text-secondary">
              An AI agent finds the passages about this step, plans the calculation, writes a PyTorch
              example, checks it and corrects its mistakes. This uses 2 to 4 of your {AI_REQUESTS_PER_DAY} AI requests
              per day.
            </p>
            <Button onClick={() => onWrite(false)} disabled={isBusy}>
              <CodeXml aria-hidden="true" className="size-4" strokeWidth={1.75} />
              Write the Guide
            </Button>
            {isBusy && (
              <p className="mt-2 text-small text-secondary">
                Another guide is being written. This one can start after it.
              </p>
            )}
          </Section>
        )
      )}
    </div>
  );
}

type LiveProps = { writing: Writing; paperId: string; onStop: () => void };

function LiveWriting({ writing, paperId, onStop }: LiveProps) {
  const current = STAGES.find(({ stage }) => stage === writing.stage);
  return (
    <>
      <Section title="The agent is working">
        <ol className="flex flex-col gap-1.5">
          {STAGES.filter(({ stage }) => writing.seen.includes(stage)).map(({ stage, text }) => {
            const isCurrent = stage === writing.stage;
            const Icon = isCurrent ? LoaderCircle : CircleCheck;
            return (
              <li
                key={stage}
                className={`flex items-center gap-2 ${isCurrent ? "font-medium" : "text-secondary"}`}
              >
                <Icon
                  aria-hidden="true"
                  className={`size-4 shrink-0 ${isCurrent ? "animate-spin" : "text-success"}`}
                  strokeWidth={1.75}
                />
                {text}
              </li>
            );
          })}
        </ol>
        <p role="status" className="sr-only">
          {current?.text}
        </p>
        <p className="my-3 text-small text-secondary">
          The free AI plan can make this take one or two minutes. Stay on this page: leaving it stops
          the agent.
        </p>
        <Button look="secondary" onClick={onStop}>
          Stop
        </Button>
      </Section>
      {writing.code && (
        <div className="border-b border-line">
          <Code code={writing.code} paperId={paperId} />
        </div>
      )}
    </>
  );
}

function Written({
  paperId,
  paperTitle,
  step,
  guide,
  isBusy,
  onWrite,
}: GuideProps & { guide: CodeGuidePart }) {
  const { content, model, is_outdated } = guide;
  const { symbols, shapes, mistakes, assumptions } = content;
  const name = fileName(step.key);
  return (
    <>
      <Section title="Overview" badge="Written by AI">
        <p>
          <MathText>{content.overview.text}</MathText>
        </p>
        <Places paperId={paperId} statement={content.overview} />
      </Section>

      {(content.steps.length > 0 || content.pseudocode.length > 0) && (
        <Section title="How it works" badge="Written by AI">
          <ol className="flex list-decimal flex-col gap-2 pl-5">
            {content.steps.map((item, index) => (
              <li key={index}>
                <MathText>{item.text}</MathText>
                <Places paperId={paperId} statement={item} />
              </li>
            ))}
          </ol>
          {content.pseudocode.length > 0 && (
            <pre className="mt-4 overflow-x-auto rounded-md border border-line bg-background p-3 font-mono text-small">
              {content.pseudocode.join("\n")}
            </pre>
          )}
        </Section>
      )}

      <section aria-label="PyTorch example" className="border-b border-line">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 bg-background px-5 py-2.5">
          <h3 className="mr-auto min-w-0 break-all font-mono text-small">{name}</h3>
          <span className="rounded bg-highlight px-2 py-0.5 text-label text-accent">
            AI example, never run
          </span>
          <CodeButtons name={name} file={asFile(step, guide, paperTitle)} />
        </div>
        <div className="border-y border-line">
          <Code
            code={content.code}
            paperId={paperId}
            sources={content.sources}
            marked={mistakes.map(({ line }) => line)}
          />
        </div>
        <div className="px-5 py-4">
          <CheckResult mistakes={mistakes} corrections={content.corrections} />
          {content.sources.length === 0 && (
            <p className="mt-2 text-small text-secondary">
              No line of this code is linked to a passage. Compare it with the steps above.
            </p>
          )}
        </div>
      </section>

      {assumptions.length > 0 && (
        <Section title="Chosen by the AI, not from the paper">
          <ul className="flex list-disc flex-col gap-1 pl-5">
            {assumptions.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Section>
      )}

      {shapes.length > 0 && (
        <Section title="Tensor shapes" badge="Written by AI">
          <Table heads={["Tensor", "Shape", "Example", "Role"]}>
            {shapes.map(({ name: tensor, shape, example, role }, index) => (
              <tr key={index} className="border-t border-line align-top">
                <td className="p-2.5 font-mono text-small">{tensor}</td>
                <td className="whitespace-nowrap p-2.5 font-mono text-small">{shape}</td>
                <td className="whitespace-nowrap p-2.5 font-mono text-small">
                  {example || <span className="font-sans text-secondary">Not sure</span>}
                </td>
                <td className="min-w-40 p-2.5">
                  <MathText>{role}</MathText>
                </td>
              </tr>
            ))}
          </Table>
          {symbols.length > 0 && (
            <div className="mt-4">
              <Table heads={["Symbol", "Example", "Meaning", "Where from"]}>
                {symbols.map(({ name: symbol, size, meaning, place }) => (
                  <tr key={symbol} className="border-t border-line align-top">
                    <td className="p-2.5 font-mono text-small">{symbol}</td>
                    <td className="p-2.5 font-mono text-small">{size}</td>
                    <td className="min-w-40 p-2.5">
                      <MathText>{meaning}</MathText>
                    </td>
                    <td className="whitespace-nowrap p-2.5">
                      {place ? (
                        <PlaceLink paperId={paperId} place={place} />
                      ) : (
                        <span className="text-label text-secondary">Example or calculated</span>
                      )}
                    </td>
                  </tr>
                ))}
              </Table>
            </div>
          )}
          <p className="mt-3 text-label text-secondary">
            The AI names the shapes. PaperLens calculates the example numbers from the symbols.
          </p>
        </Section>
      )}

      {content.concepts.length > 0 && <GoodToKnow paperId={paperId} names={content.concepts} />}

      <WrittenBy
        model={model}
        isOutdated={is_outdated}
        isBusy={isBusy}
        onWriteAgain={() => onWrite(true)}
      />
    </>
  );
}

type CheckResultProps = { mistakes: { line: number; text: string }[]; corrections: number };

function CheckResult({ mistakes, corrections }: CheckResultProps) {
  const corrected =
    corrections > 0 && ` The AI corrected its code ${corrections === 1 ? "once" : "twice"}.`;
  if (mistakes.length === 0) {
    return (
      <p className="flex items-start gap-2 text-small">
        <CircleCheck
          aria-hidden="true"
          className="mt-0.5 size-4 shrink-0 text-success"
          strokeWidth={1.75}
        />
        <span>
          <span className="font-medium">No mistakes found by reading the code.</span>
          {corrected} The check looks for syntax errors, unknown names and typical PyTorch mistakes.
          It does not run the code, so shapes and results can still be wrong.
        </span>
      </p>
    );
  }
  return (
    <div className="flex items-start gap-2 text-small">
      <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-error" strokeWidth={1.75} />
      <div>
        <p>
          <span className="font-medium">This code still has mistakes.</span>
          {corrected} Correct them yourself, or write a new guide.
        </p>
        <ul className="mt-1 list-disc pl-5">
          {mistakes.map(({ line, text }) => (
            <li key={`${line} ${text}`}>
              Line {line}: {text}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function SaveButton({ paperId, step, guide }: GuideProps & { guide: CodeGuidePart }) {
  const { explainError } = useSession();
  const [isSaved, setIsSaved] = useState(false);
  const [problem, setProblem] = useState("");

  async function save() {
    setProblem("");
    try {
      const body = guideAsNote(step, guide, shortModelName(guide.model));
      await createNote({ paper_id: paperId, kind: "note", body });
      setIsSaved(true);
    } catch (error) {
      setProblem(explainError(error));
    }
  }

  const Icon = isSaved ? BookmarkCheck : Bookmark;
  return (
    <>
      <Button look="secondary" className="!px-2.5 !py-1 !text-label" disabled={isSaved} onClick={save}>
        <Icon aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
        {isSaved ? "Saved to Notes" : "Save to Notes"}
      </Button>
      {problem && <ErrorNote>{problem}</ErrorNote>}
    </>
  );
}

// --- Shared with the other parts of this page

export function Places({ paperId, statement }: { paperId: string; statement: Statement }) {
  if (statement.places.length === 0) return null;
  return (
    <span className="mt-1 flex flex-wrap gap-x-3">
      {statement.places.map((place) => (
        <PlaceLink key={place.position} paperId={paperId} place={place} />
      ))}
    </span>
  );
}

function Table({ heads, children }: { heads: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full text-left">
        <thead className="bg-background text-label text-secondary">
          <tr>
            {heads.map((head) => (
              <th key={head} scope="col" className="p-2.5 font-medium">
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

type WrittenByProps = {
  model: string;
  isOutdated: boolean;
  isBusy: boolean;
  onWriteAgain: () => void;
};

export function WrittenBy({ model, isOutdated, isBusy, onWriteAgain }: WrittenByProps) {
  return (
    <p className="flex flex-wrap gap-x-4 gap-y-1 px-5 py-4 text-label text-secondary">
      <span>
        Written by AI ({shortModelName(model)}), so it can be wrong.
        {isOutdated && " Made with an older version of our instructions."}
      </span>
      <button
        type="button"
        disabled={isBusy}
        onClick={onWriteAgain}
        className="underline hover:text-ink disabled:opacity-60"
      >
        Write a new one
      </button>
    </p>
  );
}
