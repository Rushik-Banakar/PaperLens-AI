"use client";

import { BookOpenText } from "lucide-react";
import Link from "next/link";
import { AddPaperButton } from "@/components/add-paper";
import { PaperList } from "@/components/paper-list";
import { useSession } from "@/components/session";
import { ErrorNote } from "@/components/ui";
import { listPapers, type PaperList as Papers } from "@/lib/api";
import { isBusy } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";

const loadRecent = () => listPapers({ limit: 5 });
const hasBusyPaper = (papers: Papers) => papers.items.some(isBusy);

export function Dashboard() {
  const { profile } = useSession();
  const { value: papers, problem, reload } = usePolled(loadRecent, hasBusyPaper);
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="break-words text-headline">Welcome, {profile.display_name}</h1>
          <p className="text-secondary">Continue exploring and understanding research.</p>
        </div>
        <AddPaperButton />
      </header>

      <section aria-labelledby="papers-heading" className="flex flex-col gap-4">
        <div className="flex items-center justify-between gap-4">
          <h2 id="papers-heading" className="text-title">
            Recently Added Papers
          </h2>
          {papers && papers.total > 0 && (
            <Link href="/library" className="text-label text-secondary hover:text-ink">
              View library ({papers.total})
            </Link>
          )}
        </div>
        <ErrorNote>{problem}</ErrorNote>
        {papers && papers.items.length > 0 && (
          <PaperList papers={papers.items} onDeleted={reload} />
        )}
        {papers && papers.items.length === 0 && (
          <div className="flex flex-col items-center gap-2 rounded-lg border border-line bg-surface px-6 py-16 text-center">
            <BookOpenText aria-hidden="true" className="size-6 text-accent" strokeWidth={1.75} />
            <p className="text-title">No papers yet</p>
            <p className="max-w-sm text-secondary">
              Upload a PDF or import a paper from arXiv to start your library.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
