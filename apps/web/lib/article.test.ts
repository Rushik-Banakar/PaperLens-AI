import { expect, test } from "vitest";
import type { ArticleBlock, Note } from "./api";
import { countCharacters, findPlace, groupLists, markText, parseTable, splitArticle } from "./article";

function block(position: number, text: string, changes: Partial<ArticleBlock> = {}): ArticleBlock {
  const rest = { kind: "paragraph", level: null, caption: "", page: 1, picture: null } as const;
  return { position, text, ...rest, ...changes };
}

const heading = (position: number, text: string) => block(position, text, { kind: "heading", level: 1 });

function note(changes: Partial<Note>): Note {
  return {
    id: "n",
    kind: "highlight",
    body: "",
    paper_id: "p",
    paper_title: "",
    section: "",
    page: 1,
    position: 0,
    start_offset: 0,
    end_offset: 1,
    quote: "",
    revision: 1,
    created_at: "",
    updated_at: "",
    ...changes,
  };
}

const texts = (blocks: ArticleBlock[]) => blocks.map(({ text }) => text);

test("separates the title page from the article", () => {
  const blocks = [heading(0, "My  Paper"), heading(1, "Ada and Bob"), heading(2, "Abstract"), block(3, "We")];
  const { front, body } = splitArticle(blocks, "My paper");
  expect(texts(front)).toEqual(["Ada and Bob"]);
  expect(texts(body)).toEqual(["Abstract", "We"]);
});

test.each(["1 Introduction", "I. INTRODUCTION", "Abstract—We show"])("starts the article at %s", (text) => {
  expect(texts(splitArticle([block(0, "Ada"), block(1, text)], "T").body)).toEqual([text]);
});

test("shows everything when there is no clear start", () => {
  const { front, body } = splitArticle([block(0, "One"), block(1, "Two")], "T");
  expect([texts(front), texts(body)]).toEqual([[], ["One", "Two"]]);
});

test("groups list items that follow each other", () => {
  const item = { kind: "list_item" } as const;
  const groups = groupLists([block(0, "a", item), block(1, "b", item), block(2, "c"), block(3, "d", item)]);
  expect(groups.map(texts)).toEqual([["a", "b"], ["c"], ["d"]]);
});

const MATH = "\u{1d465} is a vector";

test("counts characters like the backend", () => {
  expect([countCharacters(MATH), MATH.length]).toEqual([13, 14]);
  expect(markText(MATH, [{ noteId: "n", start: 7, end: 13 }])).toEqual([
    { text: "\u{1d465} is a ", noteId: null, term: null },
    { text: "vector", noteId: "n", term: null },
  ]);
});

test("shows overlapping highlights without losing text", () => {
  const pieces = markText("abcdef", [
    { noteId: "1", start: 0, end: 4 },
    { noteId: "2", start: 2, end: 6 },
  ]);
  expect(pieces).toEqual([
    { text: "ab", noteId: "1", term: null },
    { text: "cdef", noteId: "2", term: null },
  ]);
});

test("marks a term that is partly highlighted", () => {
  const term = { term: "bcd", position: 0, start: 1, end: 4 };
  const pieces = markText("abcdef", [{ noteId: "1", start: 0, end: 3 }], [term]);
  expect(pieces.map(({ text }) => text)).toEqual(["a", "bc", "d", "ef"]);
  expect(pieces.map((piece) => piece.term)).toEqual([null, "bcd", "bcd", null]);
  expect(pieces.map((piece) => piece.noteId)).toEqual(["1", "1", null, null]);
});

test("finds a note where it was saved, even if the words appear earlier", () => {
  const blocks = [block(0, "vector"), block(1, MATH)];
  const saved = note({ position: 1, start_offset: 7, end_offset: 13, quote: "vector" });
  expect(findPlace(blocks, saved)).toEqual({ position: 1, start: 7, end: 13 });
});

test("finds a note again after the blocks have moved", () => {
  const moved = note({ position: 1, start_offset: 7, end_offset: 13, quote: "vector" });
  expect(findPlace([block(0, "New"), block(1, "Other"), block(2, MATH)], moved)).toEqual({
    position: 2,
    start: 7,
    end: 13,
  });
  expect(findPlace([block(0, "New")], moved)).toBeNull();
});

test("finds a bookmarked figure by its caption", () => {
  const figure = block(4, "", { kind: "figure", caption: "Figure 1: A cat" });
  const bookmark = note({ kind: "bookmark", position: 2, start_offset: null, end_offset: null, quote: "Figure 1: A cat" });
  expect(findPlace([figure], bookmark)?.position).toBe(4);
});

test("reads a table", () => {
  const markdown = "| Model | P(a\\|b) |\n|-------|:---:|\n| BERT | 1 |\n| | - |";
  expect(parseTable(markdown)).toEqual([["Model", "P(a|b)"], ["BERT", "1"], ["", "-"]]);
});
