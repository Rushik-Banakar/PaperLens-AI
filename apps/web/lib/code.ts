/** Rules for Research-to-Code. No React here. */

import type { CodeGuidePart, CodeStep, GuideStage } from "./api";
import { describePlace } from "./chat";

export type CodeToken =
  | { kind: "text" | "keyword" | "string" | "comment"; text: string }
  | { kind: "mark"; number: number };

const TOKEN =
  /("""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)|(#[^\n]*)|([A-Za-z_]\w*)/g;
const KEYWORDS = new Set(
  ("and as assert async await break class continue def del elif else except False finally for from " +
    "global if import in is lambda None nonlocal not or pass raise return True try while with yield").split(" "),
);
const MARK = /\[C(\d+)\]/g;

/** The code in lines, with the kind of every piece. Only for colors: it does not check anything. */
export function readCode(code: string): CodeToken[][] {
  const lines: CodeToken[][] = [[]];
  function add(kind: "text" | "keyword" | "string" | "comment", text: string) {
    text.split("\n").forEach((part, index) => {
      if (index > 0) lines.push([]);
      if (part) lines.at(-1)?.push({ kind, text: part });
    });
  }
  let end = 0;
  for (const match of code.matchAll(TOKEN)) {
    const [text, string, comment] = match;
    if (!string && !comment && !KEYWORDS.has(text)) continue;
    add("text", code.slice(end, match.index));
    if (comment) addComment(comment);
    else add(string ? "string" : "keyword", text);
    end = match.index + text.length;
  }
  add("text", code.slice(end));
  return lines;

  function addComment(comment: string) {
    let from = 0;
    for (const mark of comment.matchAll(MARK)) {
      add("comment", comment.slice(from, mark.index));
      lines.at(-1)?.push({ kind: "mark", number: Number(mark[1]) });
      from = mark.index + mark[0].length;
    }
    add("comment", comment.slice(from));
  }
}

/** "multi-head-attention" becomes "multi_head_attention.py". */
export const fileName = (key: string) => `${key.replaceAll("-", "_")}.py`;

/** The code as a file. It says where it comes from, and names places instead of [C2]. */
export function asFile(step: CodeStep, { content }: CodeGuidePart, paperTitle: string): string {
  const code = content.code.replace(MARK, (_, number: string) => {
    const source = content.sources.find((item) => item.number === Number(number));
    return source ? `(paper: ${describePlace(source)})` : "";
  });
  return [
    `# ${step.title}, an example for the paper "${paperTitle}"`,
    "# Written by AI and never run. It is not the authors' code, and it can be wrong.",
    "",
    code,
    "",
  ].join("\n");
}

/** The text of a note. The longest note is 20,000 characters, and a guide is much shorter. */
export function guideAsNote(step: CodeStep, guide: CodeGuidePart, model: string): string {
  const { overview, steps, pseudocode, shapes, code, assumptions, mistakes } = guide.content;
  const list = (lines: string[]) => lines.map((line) => `- ${line}`).join("\n");
  return [
    `${step.title}: how to build it (written by AI, ${model}; the code was never run)`,
    overview.text,
    steps.length > 0 && `Steps\n${steps.map(({ text }, i) => `${i + 1}. ${text}`).join("\n")}`,
    pseudocode.length > 0 && `Pseudocode\n${pseudocode.join("\n")}`,
    `PyTorch example\n${code.replace(/[ \t]*\[C\d+\]/g, "")}`,
    mistakes.length > 0 &&
      `Mistakes in this code\n${list(mistakes.map(({ line, text }) => `Line ${line}: ${text}`))}`,
    assumptions.length > 0 && `Chosen by the AI, not from the paper\n${list(assumptions)}`,
    shapes.length > 0 && `Tensor shapes\n${list(shapes.map(({ name, shape }) => `${name}: ${shape}`))}`,
  ]
    .filter(Boolean)
    .join("\n\n")
    .slice(0, 20_000);
}

/** What the agent is doing, in its usual order. Not every guide needs all of it. */
export const STAGES: { stage: GuideStage; text: string }[] = [
  { stage: "finding", text: "Finding the right passages" },
  { stage: "planning", text: "Planning the calculation" },
  { stage: "looking_up", text: "Looking for missing details" },
  { stage: "writing", text: "Writing the code" },
  { stage: "checking", text: "Checking the code" },
  { stage: "fixing", text: "Correcting mistakes" },
];

/** Links to one part of the page: "#step-softmax", or "#check". */
export const CHECK = "check";
export const partHash = (part: string) => (part === CHECK ? "#check" : `#step-${part}`);

export function findPart(steps: CodeStep[], hash: string): string | undefined {
  if (hash === "#check") return CHECK;
  return steps.find(({ key }) => hash === `#step-${key}`)?.key;
}
