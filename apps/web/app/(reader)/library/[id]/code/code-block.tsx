"use client";

import { Check, Copy, Download } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui";
import type { CodeGuide } from "@/lib/api";
import { describePlace } from "@/lib/chat";
import { readCode } from "@/lib/code";

const COLORS = {
  text: "",
  keyword: "font-medium text-accent",
  string: "text-success",
  comment: "text-secondary",
};

type CodeProps = {
  code: string;
  paperId: string;
  sources?: CodeGuide["sources"];
  /** Lines with mistakes. */
  marked?: number[];
};

/** Python code with colors and line numbers. Marks like [C2] open the paper. */
export function Code({ code, paperId, sources = [], marked = [] }: CodeProps) {
  return (
    <div
      role="region"
      aria-label="Code"
      tabIndex={0}
      className="overflow-x-auto py-3 font-mono text-small"
    >
      <pre className="w-max min-w-full">
        {readCode(code).map((line, index) => (
          <div key={index} className={`flex px-4 ${marked.includes(index + 1) ? "bg-error-soft" : ""}`}>
            <span aria-hidden="true" className="mr-4 w-6 shrink-0 select-none text-right text-line-strong">
              {index + 1}
            </span>
            <code>
              {line.length === 0 && "\n"}
              {line.map((token, place) => {
                if (token.kind !== "mark") {
                  return (
                    <span key={place} className={COLORS[token.kind]}>
                      {token.text}
                    </span>
                  );
                }
                const source = sources.find(({ number }) => number === token.number);
                if (!source) return null;
                return (
                  <Link
                    key={place}
                    href={`/library/${paperId}/read#block-${source.position}`}
                    title={source.quote}
                    aria-label={`In the paper: ${describePlace(source)}`}
                    className="ml-1 select-none rounded bg-highlight px-1.5 font-sans text-label text-accent hover:bg-line"
                  >
                    {describePlace(source)}
                  </Link>
                );
              })}
            </code>
          </div>
        ))}
      </pre>
    </div>
  );
}

const SMALL = "!px-2.5 !py-1 !text-label";

export function CodeButtons({ name, file }: { name: string; file: string }) {
  const [isCopied, setIsCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(file);
      setIsCopied(true);
      setTimeout(() => setIsCopied(false), 2000);
    } catch {
      // Not allowed by the browser. The download still works.
    }
  }

  function download() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([file], { type: "text/x-python" }));
    link.download = name;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  const Icon = isCopied ? Check : Copy;
  return (
    <span className="flex gap-2">
      <Button look="secondary" className={SMALL} onClick={copy}>
        <Icon aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
        <span role="status">{isCopied ? "Copied" : "Copy Code"}</span>
      </Button>
      <Button look="secondary" className={SMALL} onClick={download} aria-label={`Download ${name}`}>
        <Download aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
      </Button>
    </span>
  );
}
