"use client";

import { useCallback, useEffect, useState } from "react";
import { AddPaperButton } from "@/components/add-paper";
import { DemoCredits } from "@/components/demo";
import { PaperList } from "@/components/paper-list";
import { Button, ErrorNote, INPUT } from "@/components/ui";
import { listPapers, type PaperList as Papers } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import { isBusy, STATUS_LABELS } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";

const PAGE_SIZE = 20;
const hasBusyPaper = (papers: Papers) => papers.items.some(isBusy);

export function LibraryView() {
  const [typed, setTyped] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);

  // Search after a short pause, not after every letter.
  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(typed);
      setOffset(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [typed]);

  const load = useCallback(
    () => listPapers({ search, status, offset, limit: PAGE_SIZE }),
    [search, status, offset],
  );
  const { value: papers, problem, reload } = usePolled(load, hasBusyPaper);
  const filtered = search !== "" || status !== "";

  function afterDelete() {
    // Go back one page if this was the last paper on the page.
    if (papers?.items.length === 1 && offset > 0) setOffset(offset - PAGE_SIZE);
    else reload();
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-headline">Research Library</h1>
          <p className="text-secondary">Manage and revisit your research papers.</p>
        </div>
        <AddPaperButton />
      </header>

      <div className="flex flex-wrap gap-3 rounded-xl border border-line bg-surface p-3">
        <input
          type="search"
          aria-label="Search title, author or arXiv ID"
          placeholder="Search title or author..."
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          maxLength={200}
          className={`${INPUT} sm:max-w-xs`}
        />
        <select
          aria-label="Processing status"
          value={status}
          onChange={(event) => {
            setStatus(event.target.value);
            setOffset(0);
          }}
          className={`${INPUT} sm:max-w-48`}
        >
          <option value="">All statuses</option>
          {Object.entries(STATUS_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>

      <ErrorNote>{problem}</ErrorNote>
      {!papers && !problem && <p role="status">Loading your papers</p>}
      {papers && papers.items.length > 0 && (
        <PaperList papers={papers.items} onDeleted={afterDelete} />
      )}
      {papers && papers.items.length === 0 && (
        <div className="rounded-xl border border-line bg-surface px-6 py-16 text-center">
          <p className="text-title">{filtered ? "No matching papers" : "No papers yet"}</p>
          <p className="mt-2 text-secondary">
            {filtered
              ? "Try another word or status."
              : "Upload a PDF or import a paper from arXiv to start your library."}
          </p>
        </div>
      )}

      {papers && papers.total > PAGE_SIZE && (
        <nav aria-label="Pages" className="flex items-center justify-between gap-3">
          <Button
            look="secondary"
            disabled={offset === 0}
            onClick={() => setOffset(offset - PAGE_SIZE)}
          >
            Previous
          </Button>
          <span className="text-small text-secondary">
            {offset + 1}–{offset + papers.items.length} of {papers.total}
          </span>
          <Button
            look="secondary"
            disabled={offset + PAGE_SIZE >= papers.total}
            onClick={() => setOffset(offset + PAGE_SIZE)}
          >
            Next
          </Button>
        </nav>
      )}
      {DEMO && <DemoCredits />}
    </div>
  );
}
