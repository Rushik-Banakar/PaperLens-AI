/** Rules for the explanation card. No React here. */

import type { Explanation, Proficiency } from "./api";

/** "asked" holds other words that led to this explanation, like "LSTM". */
export type Known = Explanation & { asked?: string[] };

/** One concept in the card. "position" is empty for concepts that were not opened in the text. */
export type Step = { term: string; position: number | null };

export const MAX_STEPS = 5;

/** "Self-Attention" and "self attention" are the same concept, like in the backend. */
export function termKey(term: string): string {
  const words = term.match(/[\p{L}\p{N}]+/gu) ?? [];
  return words.join(" ").toLowerCase() || term.trim();
}

export function findSaved(
  explanations: Known[],
  term: string,
  depth: Proficiency,
): Known | undefined {
  const key = termKey(term);
  return explanations.find(
    (item) => item.depth === depth && (termKey(item.term) === key || item.asked?.includes(key)),
  );
}

/** Adds an explanation, and remembers the words that the user asked with. */
export function remember(known: Known[], explanation: Explanation, asked: string): Known[] {
  const before = known.find(({ id }) => id === explanation.id);
  const others = known.filter(({ id }) => id !== explanation.id);
  return [{ ...explanation, asked: [...(before?.asked ?? []), termKey(asked)] }, ...others];
}

/**
 * Opens a prerequisite. A concept that is already on the way goes back to it, so nobody
 * walks in circles. Returns the same steps when no further step is possible.
 */
export function stepTo(steps: Step[], term: string): Step[] {
  const index = steps.findIndex((step) => termKey(step.term) === termKey(term));
  if (index >= 0) return index === steps.length - 1 ? steps : steps.slice(0, index + 1);
  return steps.length < MAX_STEPS ? [...steps, { term, position: null }] : steps;
}

/** The text of a note made from an explanation. */
export function asNote(explanation: Explanation): string {
  const { term, depth, definition, role, example, model } = explanation;
  return [
    `${term} (AI explanation, ${depth} level, ${model})`,
    definition,
    role && `In this paper: ${role}`,
    example && `Example: ${example}`,
  ]
    .filter(Boolean)
    .join("\n\n");
}
