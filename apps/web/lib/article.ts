/** Rules for showing an article and finding the user's notes in it. No React here. */

import type { ArticleBlock, Note, TermMark } from "./api";

/** The page of everything in a paper that was read from arXiv's web version, not from a PDF. */
export const NO_PAGE = 0;

/** ", page 4", or nothing if there are no pages. */
export const pageSuffix = (page: number) => (page === NO_PAGE ? "" : `, page ${page}`);

/** Offsets count whole characters like the backend, so "𝑥" is one and not two. */
export function countCharacters(text: string): number {
  return Array.from(text).length;
}

const ARTICLE_START = /^(?:[\dIVX]+\.?\s+)?(?:abstract|introduction)\b/i;

/** Separates title page details, such as authors and addresses, from the article itself. */
export function splitArticle(blocks: ArticleBlock[], title: string) {
  const simple = (text: string) => text.toLowerCase().replace(/\s+/g, " ").trim();
  const start = blocks.findIndex((block) => block.page <= 2 && ARTICLE_START.test(block.text));
  const isTitle = (block: ArticleBlock) =>
    block.kind === "title" || (block.kind === "heading" && simple(block.text) === simple(title));
  return {
    // The page shows the title itself, so do not repeat it.
    front: blocks.slice(0, Math.max(start, 0)).filter((block) => !isTitle(block)),
    body: blocks.slice(Math.max(start, 0)).filter((block) => !isTitle(block)),
  };
}

/** Puts list items that follow each other into one list. */
export function groupLists(blocks: ArticleBlock[]): ArticleBlock[][] {
  const groups: ArticleBlock[][] = [];
  for (const block of blocks) {
    const last = groups.at(-1);
    if (block.kind === "list_item" && last?.[0].kind === "list_item") last.push(block);
    else groups.push([block]);
  }
  return groups;
}

export type Place = { position: number; start: number; end: number };

/**
 * Where a note belongs in the article. Usually where it was saved. If the paper was
 * processed again and the blocks moved, look for the same words.
 */
export function findPlace(blocks: ArticleBlock[], note: Note): Place | null {
  if (note.position === null) return null;
  const length = countCharacters(note.quote);
  const start = note.start_offset ?? 0;
  const saved = blocks.find((block) => block.position === note.position);
  if (saved && matches(saved, note.quote, start)) {
    return { position: saved.position, start, end: start + length };
  }
  for (const block of blocks) {
    const index = wordsOf(block).indexOf(note.quote);
    if (index >= 0 && note.quote) {
      const found = countCharacters(wordsOf(block).slice(0, index));
      return { position: block.position, start: found, end: found + length };
    }
  }
  return null;
}

function wordsOf(block: ArticleBlock): string {
  return block.text || block.caption;
}

function matches(block: ArticleBlock, quote: string, start: number): boolean {
  const characters = Array.from(wordsOf(block));
  return characters.slice(start, start + countCharacters(quote)).join("") === quote;
}

export type Mark = { noteId: string; start: number; end: number };
export type Piece = { text: string; noteId: string | null; term: string | null };

/** Cuts a text at highlights and terms. Where two highlights overlap, the later one is shown. */
export function markText(text: string, marks: Mark[], terms: TermMark[] = []): Piece[] {
  if (marks.length + terms.length === 0) return [{ text, noteId: null, term: null }];
  const pieces: Piece[] = [];
  Array.from(text).forEach((character, index) => {
    const isHere = ({ start, end }: { start: number; end: number }) => start <= index && index < end;
    const noteId = marks.findLast(isHere)?.noteId ?? null;
    const term = terms.find(isHere)?.term ?? null;
    const last = pieces.at(-1);
    if (last?.noteId === noteId && last.term === term) last.text += character;
    else pieces.push({ text: character, noteId, term });
  });
  return pieces;
}

/** Reads the simple Markdown tables that the parser writes. */
export function parseTable(markdown: string): string[][] {
  return markdown
    .split("\n")
    .filter((line) => line.startsWith("|") && !/^\|(?:\s*:?-{3,}:?\s*\|)+\s*$/.test(line))
    .map((line) =>
      line
        .replace(/^\||\|\s*$/g, "")
        .split(/(?<!\\)\|/)
        .map((cell) => cell.replaceAll("\\|", "|").trim()),
    );
}
