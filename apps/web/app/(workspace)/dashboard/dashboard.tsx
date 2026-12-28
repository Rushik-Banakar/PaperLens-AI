"use client";

import { BookOpenText } from "lucide-react";
import Link from "next/link";
import { AddPaperButton } from "@/components/add-paper";
import { PaperList } from "@/components/paper-list";
import { useSession } from "@/components/session";
import { buttonClass, ErrorNote } from "@/components/ui";
import { listPapers, type Paper, type PaperList as Papers } from "@/lib/api";
import { isBusy, paperLink } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";
import { Review } from "./review";

type Loaded = { added: Papers; read: Papers };

async function loadPapers(): Promise<Loaded> {
  const [added, read] = await Promise.all([
    listPapers({ limit: 5 }),
    listPapers({ sort: "read", limit: 3 }),
  ]);
  return { added, read };
}

const hasBusyPaper = ({ added }: Loaded) => added.items.some(isBusy);

export function Dashboard() {
  const { profile } = useSession();
  const { value, problem, reload } = usePolled(loadPapers, hasBusyPaper);
  const papers = value?.added;
  const [last, ...others] = value?.read.items ?? [];
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="break-words text-headline">Welcome, {profile.display_name}</h1>
          <p className="text-secondary">Continue exploring and understanding research.</p>
        </div>
        <AddPaperButton />
      </header>
      <ErrorNote>{problem}</ErrorNote>

      {last && (
        <section aria-labelledby="reading-heading" className="flex flex-col gap-4">
          <h2 id="reading-heading" className="text-title">
            Continue Reading
          </h2>
          <LastPaper paper={last} />
          {others.length > 0 && (
            <ul className="grid gap-4 sm:grid-cols-2">
              {others.map((paper) => (
                <ReadingCard key={paper.id} paper={paper} />
              ))}
            </ul>
          )}
        </section>
      )}

      {profile.memory_enabled && <Review />}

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
        {papers && papers.items.length > 0 && (
          <PaperList papers={papers.items} onDeleted={reload} />
        )}
        {papers && papers.items.length === 0 && (
          <div className="flex flex-col items-center gap-2 rounded-xl border border-line bg-surface px-6 py-16 text-center">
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

function LastPaper({ paper }: { paper: Paper }) {
  return (
    <div className="flex flex-wrap items-center gap-5 rounded-xl bg-highlight px-6 py-5">
      <div className="min-w-60 flex-1">
        <h3 className="line-clamp-2 break-words text-title">{paper.title}</h3>
        <div aria-hidden="true" className="mt-3 h-1.5 overflow-hidden rounded-full bg-surface">
          <div className="h-full bg-accent" style={{ width: `${paper.read_percent}%` }} />
        </div>
      </div>
      <Link href={paperLink(paper)} className={buttonClass("primary")}>
        Continue at {paper.read_percent}%
      </Link>
    </div>
  );
}

function ReadingCard({ paper }: { paper: Paper }) {
  return (
    <li className="rounded-xl border border-line bg-surface hover:border-line-strong">
      <Link href={paperLink(paper)} className="flex h-full flex-col justify-between gap-4 p-4">
        <span className="line-clamp-2 break-words text-sm font-medium">{paper.title}</span>
        <span className="flex items-center gap-3">
          <span aria-hidden="true" className="h-1.5 flex-1 overflow-hidden rounded-full bg-line">
            <span
              className="block h-full bg-accent"
              style={{ width: `${paper.read_percent}%` }}
            />
          </span>
          <span className="text-label text-secondary">{paper.read_percent}% read</span>
        </span>
      </Link>
    </li>
  );
}
