import { describe, expect, it } from "vitest";
import type { CodeGuide, CodeGuidePart, CodeStep } from "./api";
import { asFile, CHECK, fileName, findPart, guideAsNote, partHash, readCode } from "./code";

const STEP: CodeStep = {
  key: "multi-head-attention",
  title: "Multi-Head Attention",
  text: "",
  places: [],
  is_own: false,
};
const PLACE = { section: "3.2 Attention", page: 4, position: 20 };
const GUIDE: CodeGuidePart = {
  step: STEP.key,
  model: "x/model",
  created_at: "",
  is_outdated: false,
  content: {
    overview: { text: "It joins heads.", places: [] },
    steps: [{ text: "Split.", places: [] }],
    pseudocode: ["Q = W(x)"],
    symbols: [],
    shapes: [{ name: "Q", shape: "(B, h)", example: "(2, 8)", role: "" }],
    concepts: [],
    code: "h = 8  # heads [C2]\nx = 1  # [C7]",
    sources: [{ ...PLACE, number: 2, quote: "" }],
    assumptions: ["no bias"],
    mistakes: [{ line: 2, text: "Undefined name" }],
    corrections: 0,
    equations: [],
    figures: [],
  } satisfies CodeGuide,
};

describe("readCode", () => {
  const joined = (code: string) =>
    readCode(code)
      .map((line) => line.map((t) => (t.kind === "mark" ? `[C${t.number}]` : t.text)).join(""))
      .join("\n");

  it("finds keywords, strings, comments and marks", () => {
    expect(readCode('def f():  # sizes [C1]\n    return "if"')).toEqual([
      [
        { kind: "keyword", text: "def" },
        { kind: "text", text: " f():  " },
        { kind: "comment", text: "# sizes " },
        { kind: "mark", number: 1 },
      ],
      [
        { kind: "text", text: "    " },
        { kind: "keyword", text: "return" },
        { kind: "text", text: " " },
        { kind: "string", text: '"if"' },
      ],
    ]);
  });

  it("never loses or changes text, also in half-written code", () => {
    for (const code of ['x = """a\n# no comment\n', "s = 'it\\'s' # c", 'a = "open\nb = 1\n\n', "", "définir = 1"]) {
      expect(joined(code)).toBe(code);
    }
    expect(readCode('"""a\nb"""').every((line) => line[0].kind === "string")).toBe(true);
  });
});

describe("files and notes", () => {
  it("names the place in the paper and says that the code is not tested", () => {
    expect(fileName(STEP.key)).toBe("multi_head_attention.py");
    const file = asFile(STEP, GUIDE, "A Paper");
    expect(file).toContain("never run");
    expect(file).toContain("h = 8  # heads (paper: §3.2 · p. 4)");
    expect(file).not.toContain("[C");
  });

  it("puts everything important into a note", () => {
    const note = guideAsNote(STEP, GUIDE, "model");
    for (const text of ["1. Split.", "Q = W(x)", "h = 8  # heads\n", "Line 2: Undefined", "no bias", "Q: (B, h)"]) {
      expect(note).toContain(text);
    }
  });
});

it("finds the part in a link", () => {
  expect(findPart([STEP], partHash(STEP.key))).toBe(STEP.key);
  expect(findPart([STEP], partHash(CHECK))).toBe(CHECK);
  expect(findPart([STEP], "#step-other")).toBeUndefined();
});
