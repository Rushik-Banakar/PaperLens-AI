/** Rules for conversations and summaries. No React here. */

import type { ArticleBlock, ChatEvent, Source, SummaryItem, Turn } from "./api";

export type Inline =
  | { kind: "text"; text: string }
  | { kind: "bold"; text: string }
  | { kind: "code"; text: string }
  | { kind: "mark"; number: number };
export type AnswerBlock = { kind: "paragraph" | "list"; lines: Inline[][] };

const INLINE = /\[C(\d+)\]|\*\*([^*\n]+)\*\*|`([^`\n]+)`/g;
const LIST_ITEM = /^\s*(?:[-*•]|\d+[.)])\s+/;
/** The beginning of something that has not arrived completely yet, like "[C1" or "**". */
const HALF_MARK = /\s*\[(?:C\d*)?$|(?:^|\s+)(?:- )?(?:\*\*?|`)$/;

const LATEX: [RegExp, string][] = [
  [/\\(?:text|mathrm|mathbf|mathit|operatorname)\{([^{}]*)\}/g, "$1"],
  [/([_^])\{([^{}]*)\}/g, "$1$2"],
  [/\\sqrt\{([^{}]*)\}/g, "√($1)"],
  [/\\d?frac\{([^{}]*)\}\{([^{}]*)\}/g, "($1)/($2)"],
  [/\\(?:times)\b/g, "×"],
  [/\\(?:cdot)\b/g, "·"],
  [/\\(?:left|right)\b/g, ""],
  [/\(([\w√]+)\)(?=\/|$)/g, "$1"], // "(1)/(d_k)" is easier to read as "1/d_k".
  [/\/\(([\w√]+)\)/g, "/$1"],
  [/\\(?=[a-zA-Z])/g, ""], // "\alpha" becomes "alpha".
];

/** We ask the model for simple symbols, but sometimes it still writes "$\sqrt{d_k}$". */
export function simplifyFormulas(text: string): string {
  return text.replace(/\$([^$\s](?:[^$\n]*[^$\s])?)\$/g, (whole, formula: string) => {
    if (!/[\\_^{]/.test(formula) && formula.length > 1) return whole; // Money, not a formula.
    const simple = LATEX.reduce((value, [from, to]) => value.replace(from, to), formula);
    return `\`${simple}\``;
  });
}

/** Without any signs, for notes and buttons. */
export function plainText(text: string): string {
  return simplifyFormulas(text).replaceAll("**", "").replaceAll("`", "");
}

/** Reads the few Markdown signs that we allow. Everything else is shown as it is. */
export function parseAnswer(answer: string): AnswerBlock[] {
  const blocks: AnswerBlock[] = [];
  let isNewParagraph = true;
  for (const line of simplifyFormulas(answer).replace(HALF_MARK, "").split("\n")) {
    if (!line.trim()) {
      isNewParagraph = true;
      continue;
    }
    const kind = LIST_ITEM.test(line) ? "list" : "paragraph";
    const last = blocks.at(-1);
    const parts = parseLine(line.replace(LIST_ITEM, "").replace(/^#+\s+/, ""));
    if (last?.kind === kind && (kind === "list" || !isNewParagraph)) last.lines.push(parts);
    else blocks.push({ kind, lines: [parts] });
    isNewParagraph = false;
  }
  return blocks;
}

function parseLine(line: string): Inline[] {
  const parts: Inline[] = [];
  let end = 0;
  for (const match of line.matchAll(INLINE)) {
    if (match.index > end) parts.push({ kind: "text", text: line.slice(end, match.index) });
    if (match[1]) parts.push({ kind: "mark", number: Number(match[1]) });
    else if (match[2]) parts.push({ kind: "bold", text: match[2] });
    else parts.push({ kind: "code", text: match[3] });
    end = match.index + match[0].length;
  }
  if (end < line.length) parts.push({ kind: "text", text: line.slice(end) });
  return parts;
}

/** Collects pieces of a "server-sent events" stream, and returns the complete events. */
export class EventReader<Event = ChatEvent> {
  private waiting = "";

  read(piece: string): Event[] {
    const parts = (this.waiting + piece).split("\n\n");
    this.waiting = parts.pop() ?? "";
    return parts
      .filter((part) => part.startsWith("data: "))
      .map((part) => JSON.parse(part.slice("data: ".length)) as Event);
  }
}

/** "§3.2.1 · p. 4", or the name of a section without a number. A web page has no page numbers. */
export function describePlace(source: { section: string; page: number | null }): string {
  const number = /^([\dA-Z]+(?:\.\d+)*)\.?\s/.exec(source.section)?.[1];
  const isNumber = number !== undefined && /\d|^[A-Z]$/.test(number) && number !== "A";
  const name = isNumber ? `§${number}` : shorten(source.section, 28) || "Text";
  return !source.page ? name : `${name} · p. ${source.page}`;
}

/** Where a source is now. The blocks can move when a paper is processed again. */
export function findSource(blocks: ArticleBlock[], source: Source): number | null {
  if (source.position === null) return null;
  const has = (block?: ArticleBlock) =>
    block !== undefined && (block.text.includes(source.quote) || block.caption.includes(source.quote));
  const saved = blocks.find((block) => block.position === source.position);
  if (has(saved)) return source.position;
  return blocks.find(has)?.position ?? saved?.position ?? null;
}

/** The text of a note made from an answer. */
export function turnAsNote(turn: Turn): string {
  const sources = turn.sources.map((source) => {
    const place = describePlace(source);
    const isElsewhere = source.kind !== "paper";
    return `[${source.number}] ${isElsewhere ? `${source.title}, ` : ""}${place}`;
  });
  return [
    `${turn.question} (AI answer, ${turn.model})`,
    plainText(turn.answer).replace(/\[C(\d+)\]/g, "[$1]"),
    sources.length > 0 && `Sources:\n${sources.join("\n")}`,
  ]
    .filter(Boolean)
    .join("\n\n");
}

export const PARTS = ["problem", "approach", "outcome"] as const;

export const TOPICS = {
  overview: "Executive overview",
  problem: "Research problem",
  motivation: "Motivation",
  gaps: "Existing research gaps",
  method: "Proposed methodology",
  architecture: "Model architecture",
  data: "Training data",
  results: "Experimental results",
  contributions: "Key contributions",
  limitations: "Limitations",
  future: "Future research directions",
};
export type Topic = keyof typeof TOPICS;

export function summaryAsNote(items: SummaryItem[], model: string): string {
  const written = items.filter((item) => item.text);
  return [
    `Summary (written by AI, ${model})`,
    ...written.map((item) => `${TOPICS[item.topic as Topic] ?? "Section"}\n${item.text}`),
  ].join("\n\n");
}

function shorten(text: string, limit: number): string {
  return text.length <= limit ? text : `${text.slice(0, limit).trimEnd()}…`;
}
