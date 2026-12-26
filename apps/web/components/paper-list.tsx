"use client";

import { Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { deletePaper, type Paper, type PaperStatus } from "@/lib/api";
import { describeSource, formatDate, paperLink, STATUS_LABELS } from "@/lib/papers";
import { Modal } from "./modal";
import { useSession } from "./session";
import { Button, ErrorNote } from "./ui";

const BADGE_COLORS: Record<PaperStatus, string> = {
  queued: "bg-background text-secondary",
  processing: "bg-highlight text-ink",
  ready: "bg-success-soft text-success",
  partial: "border border-line-strong bg-surface text-ink",
  failed: "bg-error-soft text-error-ink",
  canceled: "bg-background text-secondary",
};

export function StatusBadge({ status }: { status: PaperStatus }) {
  return (
    <span className={`whitespace-nowrap rounded px-2 py-1 text-label ${BADGE_COLORS[status]}`}>
      {STATUS_LABELS[status]}
    </span>
  );
}

type PaperListProps = { papers: Paper[]; onDeleted: () => void };

export function PaperList({ papers, onDeleted }: PaperListProps) {
  return (
    <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
      {papers.map((paper) => (
        <li key={paper.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 p-4 sm:flex-nowrap">
          <div className="min-w-0 basis-full sm:flex-1 sm:basis-0">
            <Link
              href={paperLink(paper)}
              className="line-clamp-2 break-words text-sm font-medium hover:underline"
            >
              {paper.title}
            </Link>
            <p className="mt-1 truncate text-small text-secondary">
              {paper.last_read_at && `${paper.read_percent}% read · `}
              {describeSource(paper)}
            </p>
          </div>
          <span className="whitespace-nowrap text-small text-secondary">
            {formatDate(paper.created_at)}
          </span>
          <span className="sm:w-36">
            <StatusBadge status={paper.status} />
          </span>
          <DeletePaperButton paper={paper} onDeleted={onDeleted} compact />
        </li>
      ))}
    </ul>
  );
}

type DeleteProps = { paper: Paper; onDeleted: () => void; compact?: boolean };

export function DeletePaperButton({ paper, onDeleted, compact = false }: DeleteProps) {
  const { explainError } = useSession();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function confirm() {
    setBusy(true);
    setProblem("");
    try {
      await deletePaper(paper.id);
      setOpen(false);
      onDeleted();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button
        look="quiet"
        aria-label={`Delete ${paper.title}`}
        onClick={() => setOpen(true)}
        className={compact ? "ml-auto" : ""}
      >
        <Trash2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
        {!compact && "Delete"}
      </Button>
      {open && (
        <Modal title="Delete this paper?" busy={busy} onClose={() => setOpen(false)}>
          <div className="flex flex-col gap-4 p-6">
            <p className="break-words text-secondary">
              “{paper.title}”, its PDF and everything read from it will be deleted. This cannot be
              undone. Your notes and comparisons keep their text.
            </p>
            <ErrorNote>{problem}</ErrorNote>
            <div className="flex justify-end gap-3">
              <Button look="secondary" disabled={busy} onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button look="danger" busy={busy} onClick={confirm}>
                Delete paper
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}
