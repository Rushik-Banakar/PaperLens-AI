"use client";

import { BookOpenText } from "lucide-react";
import { useSession } from "@/components/session";

export function Dashboard() {
  const { profile } = useSession();
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-8">
      <header className="flex flex-col gap-1">
        <h1 className="text-headline break-words">Welcome, {profile.display_name}</h1>
        <p className="text-secondary">Continue exploring and understanding research.</p>
      </header>

      <section aria-labelledby="papers-heading" className="flex flex-col gap-4">
        <h2 id="papers-heading" className="text-title">
          Your papers
        </h2>
        <div className="flex flex-col items-center gap-2 rounded-lg border border-line bg-surface px-6 py-16 text-center">
          <span className="mb-2 inline-flex size-10 items-center justify-center rounded-md border border-line bg-background text-accent">
            <BookOpenText aria-hidden="true" className="size-5" strokeWidth={1.75} />
          </span>
          <p className="text-title">No papers yet</p>
          <p className="max-w-sm text-secondary">
            Your papers and reading progress will appear here. Uploading papers is coming next.
          </p>
        </div>
      </section>
    </div>
  );
}
