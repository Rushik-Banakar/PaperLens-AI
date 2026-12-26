/** Shared by the equation explorer and the figure explorer. */

import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Button, buttonClass, ErrorNote } from "@/components/ui";

export type Problem = { code: string; message: string };

type SectionProps = {
  id?: string;
  title: string;
  /** Where the content comes from, like "Written by AI". */
  badge?: string;
  isGreen?: boolean;
  children: ReactNode;
};

export function Section({ id, title, badge, isGreen = false, children }: SectionProps) {
  return (
    <section id={id} className="border-b border-line p-5">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="font-medium">{title}</h3>
        {badge && (
          <span
            className={`shrink-0 rounded px-2 py-0.5 text-label ${
              isGreen ? "bg-success-soft text-success" : "bg-highlight text-accent"
            }`}
          >
            {badge}
          </span>
        )}
      </div>
      {children}
    </section>
  );
}

type ProgressProps = {
  /** What the user is waiting for. Empty if nothing is happening. */
  waiting: string;
  problem: Problem | null;
  onRetry: () => void;
};

export function Progress({ waiting, problem, onRetry }: ProgressProps) {
  if (waiting) {
    return (
      <p role="status" className="flex items-center gap-2 text-secondary">
        <LoaderCircle aria-hidden="true" className="size-4 shrink-0 animate-spin" />
        {waiting}
      </p>
    );
  }
  if (!problem) return null;
  return (
    <div className="flex flex-col items-start gap-3">
      <ErrorNote>{problem.message}</ErrorNote>
      {problem.code === "CONSENT_REQUIRED" ? (
        <Link href="/settings" className={buttonClass("secondary")}>
          Open Settings
        </Link>
      ) : (
        problem.code !== "AI_NOT_SET_UP" && (
          <Button look="secondary" onClick={onRetry}>
            Try again
          </Button>
        )
      )}
    </div>
  );
}

export const shortModelName = (model: string) => model.split("/").at(-1) ?? model;
