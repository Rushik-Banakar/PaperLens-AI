"use client";

import { useState } from "react";
import { type ConceptStatus, setConceptStatus, updateProfile } from "@/lib/api";
import { STATUSES } from "@/lib/graph";
import { useSession } from "./session";
import { Button, ErrorNote } from "./ui";

type UnderstandingProps = {
  conceptKey: string;
  status: ConceptStatus;
  needsReview: boolean;
  onChanged: (status: ConceptStatus) => void;
};

/** The user says how well they know a concept. This is the only way it is remembered. */
export function Understanding({ conceptKey, status, needsReview, onChanged }: UnderstandingProps) {
  const { profile, setProfile, explainError } = useSession();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  const choose = (next: ConceptStatus) =>
    run(async () => {
      await setConceptStatus(conceptKey, next);
      onChanged(next);
    });

  if (!profile.memory_enabled) {
    return (
      <div className="flex flex-col items-start gap-2">
        <p className="text-small text-secondary">
          Turn on the learning memory to mark what you know. You can see and delete everything it
          saves in Settings.
        </p>
        <Button
          look="secondary"
          busy={busy}
          onClick={() =>
            run(async () =>
              setProfile(await updateProfile(profile.revision, { memory_enabled: true })),
            )
          }
        >
          Turn On Learning Memory
        </Button>
        <ErrorNote>{problem}</ErrorNote>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <div role="group" aria-label="Your understanding" className="grid grid-cols-3 gap-2">
        {STATUSES.map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={status === value}
            disabled={busy}
            onClick={() => choose(value)}
            className={`rounded-md border px-1 py-2 text-label disabled:opacity-60 ${
              status === value
                ? "border-accent bg-highlight"
                : "border-line text-secondary hover:border-line-strong hover:text-ink"
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {needsReview ? (
        <div className="flex flex-col items-start gap-2 rounded-md border border-line bg-background p-3">
          <p className="text-small">
            You marked this as understood more than 30 days ago. Do you still know it?
          </p>
          <Button look="secondary" disabled={busy} onClick={() => choose("understood")}>
            Yes, I Still Know It
          </Button>
        </div>
      ) : (
        <p className="text-small text-secondary">Only you change this. Reading does not count.</p>
      )}
      <ErrorNote>{problem}</ErrorNote>
    </div>
  );
}
