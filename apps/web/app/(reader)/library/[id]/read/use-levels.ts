"use client";

import { useState } from "react";
import { useSession } from "@/components/session";
import type { ConceptStatus, Proficiency, SavedStatus } from "@/lib/api";
import { termKey } from "@/lib/explanations";
import { levelFor } from "@/lib/memory";

/** What the explanation card needs to know about the user's level and learning memory. */
export type Levels = {
  /** Null until the user chooses a level. Their choice then counts for all terms. */
  chosenDepth: Proficiency | null;
  onDepth: (depth: Proficiency) => void;
  levelOf: (term: string) => Proficiency;
  statuses: SavedStatus[];
  onStatus: (conceptKey: string, status: ConceptStatus) => void;
};

/** Returns the levels, and a function for statuses that are loaded later. */
export function useLevels(saved: SavedStatus[]): [Levels, (statuses: SavedStatus[]) => void] {
  const { profile } = useSession();
  const [chosenDepth, onDepth] = useState<Proficiency | null>(null);
  const [statuses, setStatuses] = useState(saved);

  const levels = {
    chosenDepth,
    onDepth,
    statuses,
    levelOf: (term: string) =>
      levelFor(
        profile.proficiency,
        statuses.find(({ key }) => key === termKey(term)),
      ),
    onStatus: (key: string, status: ConceptStatus) =>
      setStatuses((all) => [
        { key, status, needs_review: false },
        ...all.filter((old) => old.key !== key),
      ]),
  };
  return [levels, setStatuses];
}
