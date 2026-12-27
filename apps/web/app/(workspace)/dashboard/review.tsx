"use client";

import Link from "next/link";
import { StatusLabel } from "@/components/status-label";
import { getMemory } from "@/lib/api";
import { capitalize } from "@/lib/graph";
import { conceptLink, showDate, toReview } from "@/lib/memory";
import { usePolled } from "@/lib/use-polled";

const never = () => false;

/** Concepts to look at again. Shows nothing if there are none, or if they cannot be loaded. */
export function Review() {
  const { value } = usePolled(getMemory, never);
  const concepts = value ? toReview(value.concepts) : [];
  if (concepts.length === 0) return null;
  return (
    <section aria-labelledby="review-heading" className="flex flex-col gap-4">
      <h2 id="review-heading" className="text-title">
        Concepts to Look at Again
      </h2>
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {concepts.map((concept) => (
          <li
            key={concept.key}
            className="rounded-lg border border-line bg-surface hover:border-line-strong"
          >
            <Link
              href={conceptLink(concept.key)}
              className="flex h-full flex-col justify-between gap-2 p-4"
            >
              <span className="break-words text-sm font-medium">{capitalize(concept.name)}</span>
              <span className="flex flex-wrap items-center justify-between gap-2 text-label text-secondary">
                <StatusLabel status={concept.status} needsReview={concept.needs_review} />
                since {showDate(concept.changed_at)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
