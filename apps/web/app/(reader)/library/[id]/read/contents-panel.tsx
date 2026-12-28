"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import type { ArticleBlock, Paper } from "@/lib/api";
import { blockId } from "./article-body";

type ContentsPanelProps = {
  paper: Paper;
  blocks: ArticleBlock[];
  position: number;
  onGoTo: (position: number) => void;
  onClose: () => void;
};

export function ContentsPanel({ paper, blocks, position, onGoTo, onClose }: ContentsPanelProps) {
  const headings = blocks.filter((block) => block.kind === "heading");
  const current = headings.findLast((heading) => heading.position <= position);
  return (
    <>
      <button
        type="button"
        aria-label="Close contents"
        onClick={onClose}
        className="fixed inset-0 z-20 bg-shade/50 lg:hidden"
      />
      <aside
        aria-label="Contents"
        className="fixed inset-y-0 left-0 z-30 flex h-screen w-72 shrink-0 flex-col border-r border-line bg-surface lg:sticky lg:top-0 lg:z-auto lg:w-60"
      >
        <Link
          href="/library"
          className="flex h-14 shrink-0 items-center gap-2 border-b border-line px-4 text-small text-secondary hover:text-ink"
        >
          <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
          Research Library
        </Link>
        <div className="border-b border-line p-4">
          <p className="line-clamp-3 break-words text-label">{paper.title}</p>
          <Link
            href={`/library/${paper.id}`}
            className="mt-1 inline-block text-small text-secondary hover:text-ink hover:underline"
          >
            Paper details
          </Link>
          <span className="text-small text-secondary"> · </span>
          <Link
            href={`/library/${paper.id}/summary`}
            className="text-small text-secondary hover:text-ink hover:underline"
          >
            Summary
          </Link>
          <span className="text-small text-secondary"> · </span>
          <Link
            href={`/library/${paper.id}/figures`}
            className="text-small text-secondary hover:text-ink hover:underline"
          >
            Figures
          </Link>
          <span className="text-small text-secondary"> · </span>
          <Link
            href={`/library/${paper.id}/code`}
            className="text-small text-secondary hover:text-ink hover:underline"
          >
            Code
          </Link>
        </div>
        <nav aria-label="Sections" className="flex flex-1 flex-col gap-0.5 overflow-y-auto p-3">
          {headings.map((heading) => (
            <a
              key={heading.position}
              href={`#${blockId(heading.position)}`}
              aria-current={heading === current ? "location" : undefined}
              onClick={(event) => {
                event.preventDefault();
                onGoTo(heading.position);
              }}
              style={{ paddingLeft: 12 + 14 * ((heading.level ?? 1) - 1) }}
              className={`rounded-md border py-1.5 pr-2 text-small ${
                heading === current
                  ? "border-line bg-background font-medium text-ink"
                  : "border-transparent text-secondary hover:text-ink"
              }`}
            >
              {heading.text}
            </a>
          ))}
          {headings.length === 0 && (
            <p className="p-2 text-small text-secondary">No sections were found in this paper.</p>
          )}
        </nav>
      </aside>
    </>
  );
}
