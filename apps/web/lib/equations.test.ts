import { describe, expect, it } from "vitest";
import type { ArticleBlock } from "./api";
import {
  describeSize,
  equationAsNote,
  equationName,
  formatNumber,
  formatRows,
  fromGrid,
  splitMath,
  toGrid,
} from "./equations";
import { renderMath } from "./math";

const block = (text: string): ArticleBlock => ({
  position: 3,
  kind: "equation",
  level: null,
  text,
  caption: "",
  page: 4,
  picture: null,
});

describe("texts with formulas", () => {
  it("separates formulas from words", () => {
    expect(splitMath("Divide by $\\sqrt{d_k}$.")).toEqual([
      { isMath: false, text: "Divide by " },
      { isMath: true, text: "\\sqrt{d_k}" },
      { isMath: false, text: "." },
    ]);
    expect(splitMath("It costs 5$.")).toEqual([{ isMath: false, text: "It costs 5$." }]);
  });

  it("finds the number of an equation", () => {
    expect(equationName(block("y = x (12)"))).toBe("Equation (12)");
    expect(equationName(block("y = f(x)"))).toBe("Equation");
  });
});

describe("numbers", () => {
  it("keeps the form of the value", () => {
    for (const value of [2, [1, 2], [[1, 0.5], [3, 4]]]) {
      expect(fromGrid(toGrid(value), value)).toEqual(value);
    }
  });

  it("reads what people type", () => {
    expect(fromGrid([[" 0,5 "]], 1)).toBe(0.5);
    for (const text of ["", " ", "abc", "1.2.3", "Infinity"]) {
      expect(fromGrid([[text]], 1)).toBeNull();
    }
  });

  it("are easy to read", () => {
    expect([0.3302384, 2, -0.0001234, 0.01234567, 12345678].map(formatNumber)).toEqual([
      "0.3302",
      "2",
      "-1.23e-4",
      "0.01235",
      "1.23e+7",
    ]);
    expect(formatRows([[1, 0.5], [0, 1]])).toEqual(["[1, 0.5]", "[0, 1]"]);
    expect(formatRows(3)).toEqual(["3"]);
    expect([describeSize(1), describeSize([1, 2]), describeSize([[1, 2, 3]])]).toEqual([
      "",
      "2 numbers",
      "1 × 3",
    ]);
  });
});

describe("showing formulas", () => {
  it("draws a formula", () => {
    expect(renderMath("\\frac{QK^T}{\\sqrt{d_k}}", true)).toContain("katex-display");
  });

  it("returns null for something that is not a formula", () => {
    expect(renderMath("\\frac{1", false)).toBeNull();
    expect(renderMath("\\unknown{x}", false)).toBeNull();
  });

  it("never lets a formula add links, pictures or its own HTML", () => {
    const attacks = [
      "\\href{javascript:alert(1)}{x}",
      "\\url{https://example.com}",
      "\\includegraphics{https://example.com/a.png}",
      "\\htmlStyle{position:fixed}{x}",
      "\\htmlData{term=a}{x}",
      "\\text{<img src=x onerror=alert(1)>}",
    ];
    for (const attack of attacks) {
      // The words may appear as visible text, but never as a tag or an attribute.
      const html = renderMath(attack, false) ?? "";
      expect(html).not.toMatch(/<a\b|<img|<[^>]*\s(?:href|src|onerror|data-term)=/);
      expect(html).not.toMatch(/<[^>]*style="[^"]*fixed/);
    }
  });

  it("stops formulas that grow without end", () => {
    expect(renderMath("\\def\\a{\\a\\a}\\a", false)).toBeNull();
  });
});

it("makes a note", () => {
  const note = equationAsNote(
    block("A = QK (1)"),
    {
      explanation: {
        latex: "\\begin{aligned} A &= \\frac{Q}{d_k} \\\\ B &= d_k \\end{aligned}",
        unreadable: "",
        from_picture: true,
        summary: "It divides by $d_k$.",
        simple: "",
        intuition: "",
        symbols: [{ latex: "d_k", meaning: "Size", size: "", value: "64", place: null }],
        steps: [],
        prerequisites: [],
      },
      example: {
        about: "",
        inputs: [],
        steps: [{ name: "a", label: "Result", formula: "1", value: [0.5, 1] }],
      },
    },
    "qwen",
  );
  expect(note).toBe(
    [
      "Equation (1), page 4 (AI explanation, qwen)",
      "A = Q/d_k\nB = d_k",
      "It divides by d_k.",
      "Symbols\n- d_k: Size (64)",
      "Example with small numbers\n- Result: [0.5, 1]",
    ].join("\n\n"),
  );
});
