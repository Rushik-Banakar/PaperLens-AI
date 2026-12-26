import { describe, expect, it } from "vitest";
import type { Figure, FigureAnalysis } from "./api";
import { captionText, figureAsNote, figureName, findLinked } from "./figures";

const FIGURE: Figure = {
  position: 20,
  kind: "figure",
  label: "Figure 2",
  part: 0,
  caption: "Figure 2: (left) The model.",
  section: "3 Model",
  page: 4,
  text: "",
  picture: { width: 10, height: 10 },
};

describe("names", () => {
  it("uses the paper's number if there is one", () => {
    expect(figureName(FIGURE)).toBe("Figure 2");
    expect(figureName({ ...FIGURE, part: 1 })).toBe("Figure 2, part 1");
    expect(figureName({ ...FIGURE, label: "", kind: "table" })).toBe("Table on page 4");
  });

  it("does not repeat the label in the caption", () => {
    expect(captionText(FIGURE)).toBe("(left) The model.");
    expect(captionText({ ...FIGURE, label: "Figure 6", caption: "Fig. 6. Training on CIFAR." })).toBe(
      "Training on CIFAR.",
    );
    expect(captionText({ ...FIGURE, label: "", caption: "A nice cat" })).toBe("A nice cat");
    expect(captionText({ ...FIGURE, caption: "Figure 2" })).toBe("Figure 2");
  });
});

it("finds the figure of a link", () => {
  expect(findLinked([FIGURE], "#figure-20")).toBe(FIGURE);
  for (const hash of ["", "#figure-21", "#figure-", "#block-20"]) {
    expect(findLinked([FIGURE], hash)).toBeUndefined();
  }
});

it("makes a note", () => {
  const analysis: FigureAnalysis = {
    kind: "chart",
    from_picture: false,
    overview: "It shows $d_k$.",
    purpose: "",
    how_to_read: "",
    unreadable: "",
    parts: [{ name: "x", role: "Steps.", place: null }],
    findings: [
      { text: "About 3.", is_confirmed: false },
      { text: "It is 5.", is_confirmed: true },
    ],
    concepts: [],
  };
  const answer = { text: "Yes.", from_picture: true, is_confirmed: null, places: [] };
  const question = { id: "1", question: "Is it?", answer, model: "qwen", created_at: "" };
  const guess = { ...question, id: "2", answer: { ...answer, from_picture: false } };
  expect(figureAsNote(FIGURE, analysis, [question, guess], "qwen")).toBe(
    [
      "Figure 2, page 4 (AI explanation, qwen)",
      "The AI has not seen the picture, only its caption and the text.",
      "Figure 2: (left) The model.",
      "It shows d_k.",
      "Axes and lines\n- x: Steps.",
      "Findings\n- About 3. (check this in the original)\n- It is 5.",
      "Is it?\nYes.",
      "Is it?\nYes. (answered without seeing the picture)",
    ].join("\n\n"),
  );
});
