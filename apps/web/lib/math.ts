import katex from "katex";

/**
 * HTML for a LaTeX formula, or null if it cannot be shown. The formulas come from an AI model,
 * so commands that add links, pictures or HTML are switched off ("trust: false").
 */
export function renderMath(latex: string, isDisplay: boolean): string | null {
  try {
    return katex.renderToString(latex, {
      displayMode: isDisplay,
      trust: false,
      strict: "ignore",
      maxSize: 10,
      maxExpand: 200,
      throwOnError: true,
    });
  } catch {
    return null;
  }
}
