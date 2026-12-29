"use client";

import {
  ArrowLeft,
  BookOpenText,
  Circle,
  CircleAlert,
  CircleCheck,
  CircleDot,
  CodeXml,
  Columns3,
  Info,
  ListTree,
  Waypoints,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { DeletePaperButton, StatusBadge } from "@/components/paper-list";
import { PdfLink } from "@/components/pdf-link";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote } from "@/components/ui";
import { cancelPaper, getPaper, type Paper, type PaperStage, retryPaper } from "@/lib/api";
import {
  describeSource,
  formatDate,
  formatSize,
  isBusy,
  isJustAdded,
  isReadable,
  isWebVersion,
  PREPARING_NOTE,
} from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";

export function PaperView({ id }: { id: string }) {
  const router = useRouter();
  const { explainError } = useSession();
  const load = useCallback(() => getPaper(id), [id]);
  const { value: paper, problem, reload } = usePolled(load, isBusy);
  const [busy, setBusy] = useState(false);
  const [actionProblem, setActionProblem] = useState("");

  async function run(action: (id: string) => Promise<Paper>) {
    setBusy(true);
    setActionProblem("");
    try {
      await action(id);
    } catch (error) {
      setActionProblem(explainError(error));
    } finally {
      setBusy(false);
      reload(); // Also after an error: the paper may just have finished.
    }
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <Link
        href="/library"
        className="flex items-center gap-2 self-start text-small text-secondary hover:text-ink"
      >
        <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
        Return to Library
      </Link>
      <ErrorNote>{problem || actionProblem}</ErrorNote>
      {!paper && !problem && <p role="status">Loading the paper</p>}

      {paper && (
        <>
          <section className="flex flex-col gap-4 rounded-xl border border-line bg-surface p-6">
            <div className="flex flex-col gap-2">
              <div role="status">
                <StatusBadge status={paper.status} />
              </div>
              <h1 className="break-words text-xl font-semibold">{paper.title}</h1>
              <p className="break-words text-small text-secondary">{describeSource(paper)}</p>
              <p className="text-small text-secondary">
                Added {formatDate(paper.created_at)}
                {paper.page_count && ` · ${paper.page_count} ${paper.page_count === 1 ? "page" : "pages"}`} · {formatSize(paper.byte_count)}
              </p>
            </div>
            <Notice paper={paper} />
            <footer className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
              {isReadable(paper) && (
                <Link href={`/library/${paper.id}/read`} className={buttonClass()}>
                  <BookOpenText aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  Read Article
                </Link>
              )}
              {isReadable(paper) && (
                <Link href={`/library/${paper.id}/summary`} className={buttonClass("secondary")}>
                  <ListTree aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  Summary
                </Link>
              )}
              {isReadable(paper) && (
                <Link href={`/library/${paper.id}/code`} className={buttonClass("secondary")}>
                  <CodeXml aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  Research-to-Code
                </Link>
              )}
              {isReadable(paper) && (
                <Link href={`/compare?papers=${paper.id}`} className={buttonClass("secondary")}>
                  <Columns3 aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  Compare
                </Link>
              )}
              <Link href={`/discover?paper=${paper.id}`} className={buttonClass("secondary")}>
                <Waypoints aria-hidden="true" className="size-4" strokeWidth={1.75} />
                Related Papers
              </Link>
              <PdfLink paperId={paper.id} className={buttonClass("secondary")}>
                Open Original PDF
              </PdfLink>
              {paper.can_retry && (
                <Button look="secondary" busy={busy} onClick={() => run(retryPaper)}>
                  Try Again
                </Button>
              )}
              {isBusy(paper) && (
                <Button look="quiet" busy={busy} onClick={() => run(cancelPaper)}>
                  Cancel Processing
                </Button>
              )}
              <span className="ml-auto">
                <DeletePaperButton paper={paper} onDeleted={() => router.replace("/library")} />
              </span>
            </footer>
          </section>
          {paper.status !== "canceled" && !isWebVersion(paper) && <Stages paper={paper} />}
        </>
      )}
    </div>
  );
}

function Notice({ paper }: { paper: Paper }) {
  if (paper.status === "failed") return <ErrorNote>{paper.problem}</ErrorNote>;
  const text = {
    queued: "Your paper is waiting for its turn.",
    processing:
      "This usually takes a few minutes, and longer for the first paper. You can leave this page.",
    ready: isJustAdded(paper) ? PREPARING_NOTE : "The article is ready to read.",
    partial: paper.problem,
    canceled: "Processing was canceled.",
  }[paper.status];
  return (
    <p className="flex items-start gap-3 rounded-md border border-line bg-background p-4 text-small">
      <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent" strokeWidth={1.75} />
      {text}
    </p>
  );
}

const STAGES: { stage: PaperStage; title: string; text: string }[] = [
  { stage: "checking", title: "Validating document", text: "Checks the file and its page count" },
  {
    stage: "reading",
    title: "Extracting research content",
    text: "Finds the text, headings, tables, figures and equations",
  },
  {
    stage: "saving",
    title: "Reconstructing article structure",
    text: "Puts everything in reading order and saves it",
  },
];

const LOOKS = {
  done: { label: "Completed", icon: CircleCheck, color: "text-success" },
  active: { label: "In progress", icon: CircleDot, color: "text-accent" },
  failed: { label: "Failed", icon: CircleAlert, color: "text-error" },
  waiting: { label: "Pending", icon: Circle, color: "text-secondary" },
};

function findProgress(paper: Paper, index: number): keyof typeof LOOKS {
  if (paper.status === "ready" || paper.status === "partial") return "done";
  if (paper.status === "failed") {
    // The page count is only known after the check, so it shows how far we got.
    const failedAt = paper.page_count === null ? 0 : 1;
    return index < failedAt ? "done" : index === failedAt ? "failed" : "waiting";
  }
  const current = STAGES.findIndex(({ stage }) => stage === paper.stage);
  return index < current ? "done" : index === current ? "active" : "waiting";
}

function Stages({ paper }: { paper: Paper }) {
  return (
    <section
      aria-labelledby="stages-heading"
      className="rounded-xl border border-line bg-surface"
    >
      <h2 id="stages-heading" className="px-6 py-4 text-title">
        Processing Stages
      </h2>
      <ol>
        {STAGES.map(({ stage, title, text }, index) => {
          const { label, icon: Icon, color } = LOOKS[findProgress(paper, index)];
          return (
            <li key={stage} className="flex items-center gap-4 border-t border-line px-6 py-4">
              <Icon aria-hidden="true" className={`size-4 shrink-0 ${color}`} strokeWidth={1.75} />
              <span className="flex-1">
                <span className="block text-sm font-medium">
                  {index + 1}. {title}
                </span>
                <span className="text-small text-secondary">{text}</span>
              </span>
              <span className={`whitespace-nowrap text-label ${color}`}>{label}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
