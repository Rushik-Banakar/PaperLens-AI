"use client";

import { ArrowLeft, CodeXml, ListChecks, Plus } from "lucide-react";
import Link from "next/link";
import { type FormEvent, type ReactNode, useCallback, useEffect, useState } from "react";
import { type Problem, Progress } from "@/components/explorer";
import { Modal } from "@/components/modal";
import { useSession } from "@/components/session";
import { ThemeButton } from "@/components/theme-button";
import { Button, buttonClass, ErrorNote, INPUT, PageLoading } from "@/components/ui";
import {
  addCodeStep,
  ApiError,
  type CodeGuidePart,
  type CodeRoadmapPart,
  type CodeStep,
  getCode,
  type PaperCode,
  writeCodeRoadmap,
} from "@/lib/api";
import { CHECK, findPart, partHash } from "@/lib/code";
import { usePolled } from "@/lib/use-polled";
import { Guide } from "./guide";
import { SidePanel } from "./side-panel";
import { useGuideWriter } from "./use-guide-writer";
import { Validation } from "./validation";

const never = () => false;

export function CodePage({ id }: { id: string }) {
  const load = useCallback(() => getCode(id), [id]);
  const { value, problem } = usePolled(load, never);

  if (value) return <Workspace paperId={id} start={value} />;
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

function Workspace({ paperId, start }: { paperId: string; start: PaperCode }) {
  const { explainError } = useSession();
  const [code, setCode] = useState(start);
  const steps = code.roadmap?.content.steps ?? [];
  const [selected, setSelected] = useState(
    () => findPart(steps, window.location.hash) ?? steps[0]?.key ?? "",
  );
  const [isPlanning, setIsPlanning] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isAsking, setIsAsking] = useState(false); // Really replace the roadmap?

  const toProblem = (error: unknown): Problem => ({
    code: error instanceof ApiError ? error.code : "",
    message: explainError(error),
  });
  const writer = useGuideWriter(paperId, toProblem, (guide: CodeGuidePart) =>
    setCode((now) => ({
      ...now,
      guides: [...now.guides.filter(({ step }) => step !== guide.step), guide],
    })),
  );

  function select(part: string) {
    setSelected(part);
    // So that a reload or a copied link opens the same part.
    window.history.replaceState(null, "", partHash(part));
    window.scrollTo(0, 0);
  }

  useEffect(() => {
    const onHashChange = () => setSelected((now) => findPart(steps, window.location.hash) ?? now);
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, [steps]);

  async function plan(replace: boolean) {
    setIsAsking(false);
    setIsPlanning(true);
    setProblem(null);
    try {
      const roadmap = await writeCodeRoadmap(paperId, replace);
      setCode((now) => ({ ...now, roadmap, guides: replace ? [] : now.guides }));
      select(roadmap.content.steps[0].key);
    } catch (error) {
      setProblem(toProblem(error));
    } finally {
      setIsPlanning(false);
    }
  }

  const index = steps.findIndex(({ key }) => key === selected);
  const step: CodeStep | undefined = steps[index];
  const guide = code.guides.find((item) => item.step === selected);
  const waiting = isPlanning ? "Planning... The free plan can make this take up to a minute." : "";

  if (!code.roadmap) {
    return (
      <Frame paperId={paperId} title={code.title}>
        <main className="mx-auto flex max-w-xl flex-col items-start gap-4 px-6 py-16">
          <CodeXml aria-hidden="true" className="size-8 text-accent" strokeWidth={1.5} />
          <h2 className="text-headline">Build this paper step by step</h2>
          <p className="text-secondary">
            The AI splits the method into parts in the order to build them. For each part you can
            then get an explanation, a PyTorch example with the tensor shapes, and links to the
            passages in the paper.
          </p>
          <p className="text-secondary">
            Short passages of the paper are sent to a free AI provider. The code is an example: it is
            never run here, and it is not the authors&apos; code.
          </p>
          {waiting || problem ? (
            <Progress waiting={waiting} problem={problem} onRetry={() => plan(false)} />
          ) : (
            <Button onClick={() => plan(false)}>Make a Roadmap</Button>
          )}
        </main>
      </Frame>
    );
  }

  return (
    <Frame paperId={paperId} title={code.title}>
      <div className="lg:grid lg:min-h-[calc(100dvh-3.5rem)] lg:grid-rows-[1fr_auto] xl:grid-rows-1 lg:grid-cols-[16rem_minmax(0,1fr)] xl:grid-cols-[16rem_minmax(0,1fr)_19rem]">
        <nav
          aria-label="Roadmap"
          className="border-line bg-surface p-4 max-lg:border-b lg:row-span-2 lg:border-r xl:row-span-1"
        >
          <div className="lg:sticky lg:top-[4.5rem] lg:max-h-[calc(100dvh-5.5rem)] lg:overflow-y-auto">
            <h2 className="px-2 text-title">Roadmap</h2>
            <p className="mb-3 px-2 text-label text-secondary">From the first part to the last</p>
            <ol className="flex flex-col gap-0.5">
              {steps.map(({ key, title }, place) => (
                <li key={key}>
                  <PartButton
                    isSelected={key === selected}
                    isReady={code.guides.some((item) => item.step === key)}
                    isWriting={writer.writing?.step === key}
                    onClick={() => select(key)}
                  >
                    <span className="mr-2 font-mono text-label text-secondary">
                      {String(place + 1).padStart(2, "0")}
                    </span>
                    {title}
                  </PartButton>
                </li>
              ))}
            </ol>
            <div className="mt-2 border-t border-line pt-2">
              <PartButton
                isSelected={selected === CHECK}
                isReady={code.validation !== null}
                isWriting={false}
                onClick={() => select(CHECK)}
              >
                <ListChecks
                  aria-hidden="true"
                  className="mr-2 inline size-4 text-secondary"
                  strokeWidth={1.75}
                />
                Check Your Work
              </PartButton>
            </div>
            <AddStep
              paperId={paperId}
              onAdded={(roadmap) => {
                setCode((now) => ({ ...now, roadmap }));
                select(roadmap.content.steps.at(-1)?.key ?? selected);
              }}
            />
            {(waiting || problem) && (
              <div className="mt-3 px-2">
                <Progress waiting={waiting} problem={problem} onRetry={() => plan(true)} />
              </div>
            )}
            {!waiting && (
              <button
                type="button"
                disabled={writer.writing !== null}
                onClick={() => setIsAsking(true)}
                className="mt-3 px-2 text-label text-secondary underline hover:text-ink disabled:opacity-60"
              >
                Make a new roadmap
              </button>
            )}
          </div>
        </nav>

        <main className="min-w-0 border-line max-lg:border-b xl:border-r">
          {selected === CHECK ? (
            <Validation
              paperId={paperId}
              part={code.validation}
              toProblem={toProblem}
              onWritten={(validation) => setCode((now) => ({ ...now, validation }))}
            />
          ) : (
            step && (
              <Guide
                key={step.key}
                paperId={paperId}
                paperTitle={code.title}
                step={step}
                number={index + 1}
                guide={guide}
                writing={writer.writing?.step === step.key ? writer.writing : null}
                isBusy={writer.writing !== null || isPlanning}
                problem={writer.failed?.step === step.key ? writer.failed : null}
                onWrite={(replace) => writer.write(step.key, replace)}
                onStop={writer.stop}
              />
            )
          )}
        </main>

        <div className="min-w-0 border-line lg:col-start-2 lg:border-t xl:col-start-3 xl:border-t-0">
          <SidePanel
            paperId={paperId}
            guide={guide?.content}
            repositories={code.repositories}
            toProblem={toProblem}
            onFound={(repositories) => setCode((now) => ({ ...now, repositories }))}
          />
        </div>
      </div>

      {isAsking && (
        <Modal title="Make a new roadmap?" busy={false} onClose={() => setIsAsking(false)}>
          <div className="flex flex-col gap-5 p-6">
            <p>
              The new roadmap can have other steps. So your guides for this paper and the steps that
              you added are deleted. Copies in My Notes stay.
            </p>
            <div className="flex justify-end gap-3">
              <Button look="secondary" onClick={() => setIsAsking(false)}>
                Cancel
              </Button>
              <Button look="danger" onClick={() => plan(true)}>
                Replace Roadmap
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </Frame>
  );
}

function Frame({ paperId, title, children }: { paperId: string; title: string; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 flex min-h-14 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-surface px-4 py-2 md:px-6">
        <Link href={`/library/${paperId}/read`} className={buttonClass("quiet", "!px-2")}>
          <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
          <span className="max-sm:sr-only">Back to Reader</span>
        </Link>
        <h1 className="min-w-0 flex-1 truncate text-title">
          Research-to-Code
          <span className="ml-3 text-small font-normal text-secondary">{title}</span>
        </h1>
        <ThemeButton />
      </header>
      {children}
    </div>
  );
}

type PartButtonProps = {
  isSelected: boolean;
  isReady: boolean;
  isWriting: boolean;
  onClick: () => void;
  children: ReactNode;
};

function PartButton({ isSelected, isReady, isWriting, onClick, children }: PartButtonProps) {
  return (
    <button
      type="button"
      aria-current={isSelected ? "step" : undefined}
      onClick={onClick}
      className={`flex w-full items-center justify-between gap-2 rounded-md border px-2 py-1.5 text-left text-small ${
        isSelected
          ? "border-line bg-background font-medium"
          : "border-transparent text-secondary hover:text-ink"
      }`}
    >
      <span className="min-w-0 break-words">{children}</span>
      {(isReady || isWriting) && (
        <span className="shrink-0 text-label font-normal text-success">
          {isWriting ? "Writing" : "Ready"}
        </span>
      )}
    </button>
  );
}

type AddStepProps = { paperId: string; onAdded: (roadmap: CodeRoadmapPart) => void };

function AddStep({ paperId, onAdded }: AddStepProps) {
  const { explainError } = useSession();
  const [title, setTitle] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function add(event: FormEvent) {
    event.preventDefault();
    if (title.trim().length < 2) return;
    setIsBusy(true);
    setProblem("");
    try {
      onAdded(await addCodeStep(paperId, title.trim()));
      setTitle("");
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <form onSubmit={add} className="mt-3 flex flex-col gap-2 px-2">
      <div className="flex gap-2">
        <input
          aria-label="Add your own step"
          placeholder="Add your own step"
          value={title}
          maxLength={80}
          onChange={({ target }) => setTitle(target.value)}
          className={`${INPUT} !px-2 !py-1 !text-small`}
        />
        <Button
          type="submit"
          look="secondary"
          className="!px-2 !py-1"
          busy={isBusy}
          disabled={title.trim().length < 2}
          aria-label="Add step"
        >
          <Plus aria-hidden="true" className="size-4" strokeWidth={1.75} />
        </Button>
      </div>
      {problem && <ErrorNote>{problem}</ErrorNote>}
    </form>
  );
}
