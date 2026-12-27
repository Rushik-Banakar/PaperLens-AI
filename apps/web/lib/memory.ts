/** Rules for the learning memory. No React here. */

import type { ConceptStatus, Proficiency, RememberedConcept } from "./api";
import { PROFICIENCY_OPTIONS } from "./profile-options";

export const MAX_NOTES = 10;
export const MAX_NOTE_LENGTH = 200;
const MAX_SUGGESTED = 4;

type Known = { status: ConceptStatus; needs_review: boolean };

/**
 * The level an explanation starts with: one step deeper for concepts that the user understands.
 * If they said so long ago, it does not count. The user can always choose another level.
 */
export function levelFor(own: Proficiency | null, known?: Known): Proficiency {
  const levels = PROFICIENCY_OPTIONS.map(({ value }) => value);
  const level = levels.indexOf(own ?? "intermediate");
  const isKnown = known?.status === "understood" && !known.needs_review;
  return levels[Math.min(level + (isKnown ? 1 : 0), levels.length - 1)];
}

/** What to look at again. The backend already puts the most useful ones first. */
export function toReview(concepts: RememberedConcept[]): RememberedConcept[] {
  return concepts
    .filter(({ status, needs_review }) => needs_review || status === "learning")
    .slice(0, MAX_SUGGESTED);
}

export const conceptLink = (key: string) => `/graph?concept=${encodeURIComponent(key)}`;

export const showDate = (date: string) =>
  new Date(date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
