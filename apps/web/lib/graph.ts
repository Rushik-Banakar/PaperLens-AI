/** Rules for drawing the concept graph. No React here. */

import type { ConceptStatus, ShownConcept, ShownEdge } from "./api";

export const NODE = { width: 190, height: 66 };
const GAP = { x: 34, y: 52 };
const MAX_IN_ROW = 5;

export const STATUSES: [ConceptStatus, string][] = [
  ["unknown", "Not started"],
  ["learning", "Learning"],
  ["understood", "Understood"],
];

export const describeStatus = (status: ConceptStatus): string =>
  STATUSES.find(([name]) => name === status)![1];

/** "self-attention" becomes "Self-attention". Names like "word2vec" and "k-means" stay. */
export function capitalize(name: string): string {
  return /^[a-z]{3,}(?![\w]*\d)/.test(name) ? name[0].toUpperCase() + name.slice(1) : name;
}

export type Place = { x: number; y: number };

/**
 * Puts what you learn first at the bottom, and what builds on it above.
 * Concepts without a connection come last, below all others.
 */
export function layOut(concepts: ShownConcept[], edges: ShownEdge[]): Map<string, Place> {
  const levels = findLevels(concepts, edges);
  const connected = new Set(edges.flatMap(({ first, then }) => [first, then]));
  const rows: string[][] = [];
  for (let level = 0; level <= Math.max(0, ...levels.values()); level++) {
    const keys = concepts
      .map(({ key }) => key)
      .filter((key) => connected.has(key) && levels.get(key) === level);
    rows.push(...cut(sortByNeighbors(keys, rows, edges)));
  }
  rows.unshift(...cut(concepts.map(({ key }) => key).filter((key) => !connected.has(key))));

  const places = new Map<string, Place>();
  rows.forEach((row, fromBottom) => {
    row.forEach((key, index) => {
      places.set(key, {
        x: (index - (row.length - 1) / 2) * (NODE.width + GAP.x),
        y: -fromBottom * (NODE.height + GAP.y),
      });
    });
  });
  return places;
}

/** The longest way from a concept down to one that needs nothing. Loops are cut open. */
function findLevels(concepts: ShownConcept[], edges: ShownEdge[]): Map<string, number> {
  const levels = new Map<string, number>();
  const open = new Set<string>();
  function visit(key: string): number {
    const known = levels.get(key);
    if (known !== undefined) return known;
    open.add(key);
    const below = edges
      .filter(({ first, then, kind }) => kind === "needs" && then === key && !open.has(first))
      .map(({ first }) => visit(first) + 1);
    open.delete(key);
    const level = Math.max(0, ...below);
    levels.set(key, level);
    return level;
  }
  for (const { key } of concepts) visit(key);
  return levels;
}

/** Puts a concept near those below it that it is connected to, so that fewer lines cross. */
function sortByNeighbors(keys: string[], rows: string[][], edges: ShownEdge[]): string[] {
  const middle = new Map(
    rows.flatMap((row) => row.map((key, index) => [key, index - (row.length - 1) / 2] as const)),
  );
  const wish = new Map(
    keys.map((key) => {
      const near = edges.flatMap(({ first, then }) => {
        const other = first === key ? then : then === key ? first : null;
        return (other !== null && middle.get(other)) ?? [];
      });
      const known = near.filter((x): x is number => typeof x === "number");
      return [key, known.reduce((sum, x) => sum + x, 0) / Math.max(1, known.length)];
    }),
  );
  return [...keys].sort((one, other) => wish.get(one)! - wish.get(other)!);
}

function cut(row: string[]): string[][] {
  const rows: string[][] = [];
  const size = Math.ceil(row.length / Math.ceil(row.length / MAX_IN_ROW));
  for (let start = 0; start < row.length; start += size) rows.push(row.slice(start, start + size));
  return rows;
}
