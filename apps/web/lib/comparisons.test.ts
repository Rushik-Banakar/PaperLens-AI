import { describe, expect, it } from "vitest";
import type { ComparedPaper, Comparison } from "./api";
import { comparisonAsPdf } from "./comparison-pdf";
import {
  buildTimeline,
  describeMonth,
  findMissing,
  isShared,
  placeLink,
} from "./comparisons";

const CATS: ComparedPaper = {
  number: 1,
  paper_id: "a",
  title: "CatNet: Counting cats",
  name: "CatNet",
  authors: ["Ada"],
  arxiv_id: "1810.00001",
  published: "2018-10",
  items: [
    { topic: "method", text: "Uses a|b.", sources: [{ section: "3 Method", page: 2, position: 7 }] },
    { topic: "data", text: "", sources: [] },
  ],
  missing_parts: [],
};
const DOGS: ComparedPaper = {
  ...CATS,
  number: 2,
  paper_id: null,
  title: "DogNet",
  name: "DogNet",
  arxiv_id: null,
  published: "2017-06",
  items: [],
};

describe("papers", () => {
  it("finds what must still be written", () => {
    const papers = [{ ...CATS, missing_parts: ["problem", "outcome"] }, DOGS];
    expect(findMissing(papers).map(({ paper, part }) => [paper.name, part])).toEqual([
      ["CatNet", "problem"],
      ["CatNet", "outcome"],
    ]);
  });

  it("sorts by date", () => {
    expect(describeMonth("2017-06")).toBe("June 2017");
    const unknown = { ...CATS, published: null };
    expect(buildTimeline([CATS, unknown, DOGS])).toEqual([DOGS, CATS]);
  });

  it("does not link to deleted papers", () => {
    const place = { section: "3 Method", page: 2, position: 7 };
    expect(placeLink([CATS, DOGS], { ...place, paper: 1 })).toBe("/library/a/read#block-7");
    expect(placeLink([CATS, DOGS], { ...place, paper: 2 })).toBeNull();
  });
});

it("only calls results shared if different papers have them", () => {
  const benchmark = { dataset: "WMT", metric: "BLEU" };
  const one = { paper: 1, value: "28.4" };
  expect(isShared({ ...benchmark, results: [one, { paper: 1, value: "41.8" }] })).toBe(false);
  expect(isShared({ ...benchmark, results: [one, { paper: 2, value: "25" }] })).toBe(true);
});

it("exports the report", () => {
  const place = { paper: 1, section: "3 Method", page: 2, position: 7 };
  const comparison: Comparison = {
    id: "1",
    created_at: "",
    papers: [CATS, DOGS],
    analysis: {
      content: {
        similarities: [{ title: "Animals", text: "Both count.", places: [place] }],
        differences: [],
        conflicts: [],
        benchmarks: [{ dataset: "WMT", metric: "BLEU", results: [{ paper: 1, value: "28.4" }] }],
        conclusion: null,
      },
      model: "qwen",
      written_at: "",
      is_outdated: false,
    },
    questions: [
      {
        id: "1",
        question: "Who?",
        answer: {
          text: "**CatNet** [C1].",
          was_found: true,
          sources: [{ ...place, number: 1, quote: "" }],
          not_cited: [],
        },
        model: "qwen",
        created_at: "",
      },
    ],
  };
  const report = comparisonAsPdf(comparison);
  const text = JSON.stringify(report.content);
  expect(report.pageOrientation).toBe("portrait");
  expect(text).toContain("https://arxiv.org/abs/1810.00001");
  expect(text).toContain('"October 2018","June 2017"');
  expect(text).toContain('["Uses a|b.",{"text":"§3 · p. 2","style":"source"}]');
  expect(text).toContain("Not reported");
  expect(text).toContain("This paper was deleted");
  expect(text).toContain('{"text":"CatNet, §3 · p. 2","style":"source"}');
  expect(text).not.toContain("Key differences");
  expect(text).toContain("None found in the summaries.");
  expect(text).toContain("WMT, BLEU: CatNet 28.4 (cannot be compared)");
  expect(text).toContain('"CatNet [1]."');
  expect(text).toContain("[1] CatNet, §3 · p. 2");
});
