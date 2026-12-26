"use client";

import "katex/dist/katex.min.css";
import { useMemo } from "react";
import { splitMath } from "@/lib/equations";
import { renderMath } from "@/lib/math";

/** A LaTeX formula. "display" is for a formula on its own line. */
export function Formula({ latex, display = false }: { latex: string; display?: boolean }) {
  const html = useMemo(() => renderMath(latex, display), [latex, display]);
  if (html === null) return <code className="break-words font-mono text-small">{latex}</code>;
  // Safe: KaTeX makes this HTML itself, see renderMath.
  return <span dangerouslySetInnerHTML={{ __html: html }} />;
}

/** A sentence with formulas between $ signs. */
export function MathText({ children }: { children: string }) {
  return splitMath(children).map(({ isMath, text }, index) =>
    isMath ? <Formula key={index} latex={text} /> : <span key={index}>{text}</span>,
  );
}
