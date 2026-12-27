"use client";

import { ListChecks } from "lucide-react";
import { useState } from "react";
import { type Problem, Progress, Section } from "@/components/explorer";
import { MathText } from "@/components/math";
import { Button } from "@/components/ui";
import { type CodeValidationPart, writeCodeValidation } from "@/lib/api";
import { Places, WrittenBy } from "./guide";

type ValidationProps = {
  paperId: string;
  part: CodeValidationPart | null;
  toProblem: (error: unknown) => Problem;
  onWritten: (part: CodeValidationPart) => void;
};

/** How to find out if one's own code works. */
export function Validation({ paperId, part, toProblem, onWritten }: ValidationProps) {
  const [isWriting, setIsWriting] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  async function write(replace: boolean) {
    setIsWriting(true);
    setProblem(null);
    try {
      onWritten(await writeCodeValidation(paperId, replace));
    } catch (error) {
      setProblem(toProblem(error));
    } finally {
      setIsWriting(false);
    }
  }

  const content = part?.content;
  return (
    <div className="bg-surface">
      <h2 className="border-b border-line px-5 py-3 text-title">Check Your Work</h2>
      {(isWriting || problem) && (
        <Section title="Plan of checks">
          <Progress
            waiting={isWriting ? "Writing... The free plan can make this take up to a minute." : ""}
            problem={problem}
            onRetry={() => write(part !== null)}
          />
        </Section>
      )}
      {!part && !isWriting && !problem && (
        <Section title="Does your code work?">
          <p className="mb-4 text-secondary">
            The AI suggests small experiments for your own code and names the results of the paper to
            compare with. This uses one AI request.
          </p>
          <Button onClick={() => write(false)}>
            <ListChecks aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Suggest Checks
          </Button>
        </Section>
      )}
      {part && content && !isWriting && (
        <>
          {content.experiments.map((experiment, index) => (
            <Section key={index} title={`${index + 1}. ${experiment.title}`} badge="Suggested by AI">
              <p>
                <MathText>{experiment.task}</MathText>
              </p>
              <dl className="mt-3 grid gap-x-4 gap-y-2 sm:grid-cols-[8rem_minmax(0,1fr)]">
                {experiment.dataset && (
                  <>
                    <dt className="text-secondary">Data</dt>
                    <dd>{experiment.dataset}</dd>
                  </>
                )}
                {experiment.metric && (
                  <>
                    <dt className="text-secondary">Measure</dt>
                    <dd>{experiment.metric}</dd>
                  </>
                )}
                {experiment.expectation && (
                  <>
                    <dt className="text-secondary">It works if</dt>
                    <dd>
                      <MathText>{experiment.expectation}</MathText>
                    </dd>
                  </>
                )}
                <dt className="text-secondary">Paper&apos;s result</dt>
                <dd>
                  {experiment.paper_result ? (
                    <>
                      <MathText>{experiment.paper_result.text}</MathText>
                      <Places paperId={paperId} statement={experiment.paper_result} />
                    </>
                  ) : (
                    <span className="text-secondary">None found for this check</span>
                  )}
                </dd>
              </dl>
            </Section>
          ))}
          <Section title="Computers you need" badge="Written by AI">
            <p>
              <span className="font-medium">The authors used: </span>
              {content.hardware ? (
                <MathText>{content.hardware.text}</MathText>
              ) : (
                "The AI found nothing about this."
              )}
            </p>
            {content.hardware && <Places paperId={paperId} statement={content.hardware} />}
            {content.small_version && (
              <p className="mt-3">
                <span className="font-medium">A smaller version: </span>
                <MathText>{content.small_version}</MathText>
              </p>
            )}
          </Section>
          {content.missing.length > 0 && (
            <Section title="Details the AI did not find" badge="Written by AI">
              <ul className="flex list-disc flex-col gap-1 pl-5">
                {content.missing.map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
              <p className="mt-3 text-label text-secondary">
                The AI read only a part of the paper, so they may still be somewhere in it.
              </p>
            </Section>
          )}
          <WrittenBy
            model={part.model}
            isOutdated={part.is_outdated}
            isBusy={false}
            onWriteAgain={() => write(true)}
          />
        </>
      )}
    </div>
  );
}
