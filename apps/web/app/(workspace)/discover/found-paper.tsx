"use client";

import { BookOpenText, ExternalLink, FileText, Plus, Waypoints } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote } from "@/components/ui";
import { findArxivCopy, type FoundPaper, importPaper } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import { describeAuthors, describeCitations, describeSources } from "@/lib/discovery";
import { PREPARING_NOTE } from "@/lib/papers";

const SMALL = "!px-3 !py-1.5 !text-label";

type FoundPaperCardProps = {
  paper: FoundPaper;
  onAdded: (id: string) => void;
  onRelated: () => void;
};

export function FoundPaperCard({ paper, onAdded, onRelated }: FoundPaperCardProps) {
  const { explainError } = useSession();
  const abstractId = useId();
  const [isOpen, setIsOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [isMissing, setIsMissing] = useState(false); // We looked, but arXiv does not have it.
  const [isAdded, setIsAdded] = useState(false); // Just now.
  const { title, authors, year, venue, abstract, reason, arxiv_id, openalex_id, is_open, paper_id } = paper;

  async function add() {
    setBusy(true);
    setProblem("");
    try {
      const copy = arxiv_id ?? (await findArxivCopy(title, authors[0])).arxiv_id;
      if (!copy) return setIsMissing(true);
      const added = await importPaper(copy);
      setIsAdded(!added.already_existed);
      onAdded(added.paper.id);
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  const facts = [year, venue, arxiv_id && `arXiv:${arxiv_id}`, is_open && "Free to read"];
  return (
    <li className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-small text-secondary">
        <span className="min-w-0 break-words">
          <span className="mr-2 rounded border border-line bg-background px-2 py-0.5 text-label">
            {describeSources(paper)}
          </span>
          {facts.filter(Boolean).join(" · ")}
        </span>
        <span>{describeCitations(paper)}</span>
      </div>
      <h3 className="break-words text-title">{title}</h3>
      <p className="break-words text-small text-secondary">{describeAuthors(paper)}</p>
      {reason && !isOpen && (
        <p className="rounded-md bg-highlight px-3 py-2 text-small">
          <span className="font-medium">From the abstract: </span>
          <span className="break-words">{reason}</span>
        </p>
      )}
      {isOpen && (
        <p id={abstractId} className="break-words font-serif leading-relaxed">
          {abstract}
        </p>
      )}
      <ErrorNote>{problem}</ErrorNote>
      <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
        {abstract && (
          <Button
            look="secondary"
            className={SMALL}
            aria-expanded={isOpen}
            aria-controls={isOpen ? abstractId : undefined}
            onClick={() => setIsOpen(!isOpen)}
          >
            <FileText aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            {isOpen ? "Hide abstract" : "View abstract"}
          </Button>
        )}
        <a
          href={paper.link}
          target="_blank"
          rel="noopener noreferrer"
          className={buttonClass("secondary", SMALL)}
        >
          <ExternalLink aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
          Open original
        </a>
        {paper_id ? (
          <Link href={`/library/${paper_id}`} className={buttonClass("secondary", SMALL)}>
            <BookOpenText aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            In your library
          </Link>
        ) : (
          (arxiv_id || authors.length > 0) &&
          !isMissing && (
            <Button className={SMALL} busy={busy} onClick={add}>
              {!busy && <Plus aria-hidden="true" className="size-3.5" strokeWidth={1.75} />}
              {busy ? "Getting it from arXiv" : "Add to Library"}
            </Button>
          )
        )}
        {(openalex_id || arxiv_id) && (
          <Button look="quiet" className={`${SMALL} sm:ml-auto`} onClick={onRelated}>
            <Waypoints aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            Find related papers
          </Button>
        )}
      </div>
      {DEMO && isAdded && (
        <p role="status" className="rounded-md bg-highlight px-3 py-2 text-small">
          Added to your library. {PREPARING_NOTE}
        </p>
      )}
      {isMissing && (
        <p role="status" className="rounded-md bg-highlight px-3 py-2 text-small">
          We did not find this paper on arXiv.{" "}
          {DEMO
            ? "The online version can only add papers from there."
            : "If its original page offers a PDF, download it there and upload it to your library."}
        </p>
      )}
    </li>
  );
}
