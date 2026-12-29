/** Rules for the equation explorer. No React here. */

import type {
  ArticleBlock,
  EquationDerivation,
  EquationExample,
  EquationExplanation,
  Numbers,
} from "./api";
import { NO_PAGE, pageSuffix } from "./article";
import { plainText } from "./chat";

export type TextPart = { isMath: boolean; text: string };

/** The AI writes formulas in its sentences between $ signs, like "Divide by $\sqrt{d_k}$." */
export function splitMath(text: string): TextPart[] {
  return text
    .split(/\$([^$]+)\$/)
    .map((part, index) => ({ isMath: index % 2 === 1, text: part }))
    .filter((part) => part.text !== "");
}

/** The number that the authors gave it, like the "(1)" at the end. Many have none. */
export function equationName(block: ArticleBlock): string {
  const number = /\((\d{1,3}[a-z]?|[A-Z]\.\d{1,3})\)\s*$/.exec(block.text)?.[1];
  return number ? `Equation (${number})` : "Equation";
}

/** Papers from a web page have the exact formula of the authors as text, and no picture of it. */
export const hasExactFormula = (block: ArticleBlock) => block.page === NO_PAGE;

/** Numbers as the user types them, always as a table. */
export type Grid = string[][];

export function toGrid(value: Numbers): Grid {
  if (!Array.isArray(value)) return [[String(value)]];
  if (isTable(value)) return value.map((row) => row.map(String));
  return [value.map(String)];
}

/** Back to the form of the original value. Returns null if something is not a number. */
export function fromGrid(grid: Grid, original: Numbers): Numbers | null {
  const rows = grid.map((row) => row.map(readNumber));
  if (rows.some((row) => row.some((number) => !Number.isFinite(number)))) return null;
  if (!Array.isArray(original)) return rows[0][0];
  return isTable(original) ? rows : rows[0];
}

function readNumber(text: string): number {
  // In many countries people write "0,5".
  return text.trim() === "" ? NaN : Number(text.trim().replace(",", "."));
}

export function describeSize(value: Numbers): string {
  if (!Array.isArray(value)) return "";
  return isTable(value) ? `${value.length} × ${value[0].length}` : `${value.length} numbers`;
}

export function formatNumber(value: number): string {
  if (value === 0) return "0";
  const size = Math.abs(value);
  if (size < 0.001 || size >= 1e6) return value.toExponential(2);
  return String(Number(value.toFixed(size < 0.1 ? 5 : 4)));
}

/** One line for each row: "[0.5, 0.5]". */
export function formatRows(value: Numbers): string[] {
  if (!Array.isArray(value)) return [formatNumber(value)];
  const rows = isTable(value) ? value : [value];
  return rows.map((row) => `[${row.map(formatNumber).join(", ")}]`);
}

function isTable(value: Numbers): value is number[][] {
  return Array.isArray(value) && Array.isArray(value[0]);
}

/** A formula can have several lines, separated by "\\\\". */
function plainFormula(latex: string): string {
  return latex
    .replace(/\\(?:begin|end)\{\w+\*?\}|&/g, "")
    .split("\\\\")
    .map((line) => plainText(`$${line.trim()}$`))
    .join("\n");
}

type NoteParts = {
  explanation: EquationExplanation;
  derivation?: EquationDerivation;
  example?: EquationExample;
};

/** The text of a note made from everything that the user has opened. */
export function equationAsNote(
  block: ArticleBlock,
  { explanation, derivation, example }: NoteParts,
  model: string,
): string {
  const list = (lines: string[]) => lines.map((line) => `- ${line}`).join("\n");
  const symbols = explanation.symbols.map(({ latex, meaning, value }) =>
    plainText(`$${latex}$: ${meaning}${value && ` (${value})`}`),
  );
  const steps = derivation?.steps.map(({ latex, reason }) => `${plainFormula(latex)} (${plainText(reason)})`);
  const results = example?.steps.map(({ label, value }) => `${label}: ${formatRows(value).join(" ")}`);
  return [
    `${equationName(block)}${pageSuffix(block.page)} (AI explanation, ${model})`,
    explanation.latex && plainFormula(explanation.latex),
    plainText(explanation.summary),
    symbols.length > 0 && `Symbols\n${list(symbols)}`,
    explanation.intuition && `Intuition\n${plainText(explanation.intuition)}`,
    steps?.length && `Derivation\n${plainText(derivation?.note ?? "")}\n${list(steps)}`,
    results?.length && `Example with small numbers\n${list(results)}`,
  ]
    .filter(Boolean)
    .join("\n\n");
}
