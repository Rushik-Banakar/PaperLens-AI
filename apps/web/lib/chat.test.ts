import { expect, test } from "vitest";
import type { ArticleBlock, Source, Turn } from "./api";
import { describePlace, EventReader, findSource, parseAnswer, simplifyFormulas, turnAsNote } from "./chat";

const SOURCE: Source = {
  number: 1,
  kind: "paper",
  title: "A paper",
  paper_id: "p",
  arxiv_id: null,
  section: "3.2.1 Scaled Attention",
  page: 4,
  position: 7,
  quote: "We divide",
};
const block = (position: number, text: string): ArticleBlock => ({
  position,
  kind: "paragraph",
  level: null,
  text,
  caption: "",
  page: 1,
  picture: null,
});

test("splits an answer into paragraphs, lists and marks", () => {
  expect(parseAnswer("It **scales** `d_k` [C1][C2].\n\n- One\n- Two\nEnd")).toEqual([
    {
      kind: "paragraph",
      lines: [
        [
          { kind: "text", text: "It " },
          { kind: "bold", text: "scales" },
          { kind: "text", text: " " },
          { kind: "code", text: "d_k" },
          { kind: "text", text: " " },
          { kind: "mark", number: 1 },
          { kind: "mark", number: 2 },
          { kind: "text", text: "." },
        ],
      ],
    },
    { kind: "list", lines: [[{ kind: "text", text: "One" }], [{ kind: "text", text: "Two" }]] },
    { kind: "paragraph", lines: [[{ kind: "text", text: "End" }]] },
  ]);
});

test("hides a mark that is still being written, and shows HTML as text", () => {
  for (const half of ["Yes [", "Yes [C", "Yes [C1", "Yes **", "Yes\n\n- `"]) {
    expect(parseAnswer(half)[0].lines[0]).toEqual([{ kind: "text", text: "Yes" }]);
  }
  expect(parseAnswer("<b>x</b>")[0].lines[0]).toEqual([{ kind: "text", text: "<b>x</b>" }]);
});

test("turns LaTeX into simple symbols, but leaves money alone", () => {
  expect(simplifyFormulas("by $1/\\sqrt{d_k}$ or $\\frac{1}{d_{k}}$")).toBe("by `1/√d_k` or `1/d_k`");
  expect(simplifyFormulas("$O(n^2 \\cdot d)$, $x$")).toBe("`O(n^2 · d)`, `x`");
  expect(simplifyFormulas("from $5 to $10, or $20")).toBe("from $5 to $10, or $20");
});

test("puts events together that arrive in pieces", () => {
  const reader = new EventReader();
  expect(reader.read('data: {"type":"text","te')).toEqual([]);
  expect(reader.read('xt":"a"}\n\ndata: {"type":"text","text":"b"}\n\nda')).toEqual([
    { type: "text", text: "a" },
    { type: "text", text: "b" },
  ]);
});

test("describes a place shortly", () => {
  expect(describePlace(SOURCE)).toBe("§3.2.1 · p. 4");
  expect(describePlace({ section: "Abstract", page: null })).toBe("Abstract");
  expect(describePlace({ section: "A Survey of Things", page: 2 })).toBe("A Survey of Things · p. 2");
  expect(describePlace({ section: "", page: 2 })).toBe("Text · p. 2");
  expect(describePlace({ section: "3 Method", page: 0 })).toBe("§3");
});

test("finds a source again after its block moved", () => {
  const blocks = [block(7, "Something else"), block(9, "Here: We divide by it")];
  expect(findSource(blocks, SOURCE)).toBe(9);
  expect(findSource([block(7, "Changed")], SOURCE)).toBe(7);
  expect(findSource([], SOURCE)).toBeNull();
  expect(findSource(blocks, { ...SOURCE, position: null })).toBeNull();
});

test("makes a readable note from an answer", () => {
  const turn = { question: "Why?", answer: "**So** [C1].", model: "qwen", sources: [SOURCE] };
  expect(turnAsNote(turn as Turn)).toBe(
    "Why? (AI answer, qwen)\n\nSo [1].\n\nSources:\n[1] §3.2.1 · p. 4",
  );
});
