"use client";

import { Highlighter, NotebookPen } from "lucide-react";
import { type RefObject, useEffect, useState } from "react";
import { countCharacters } from "@/lib/article";

export type Passage = { position: number; start_offset: number; end_offset: number };
type Selected = { passage: Passage; top: number; left: number };

const TOOLBAR_WIDTH = 270;

type SelectionToolbarProps = {
  articleRef: RefObject<HTMLElement | null>;
  onHighlight: (passage: Passage) => void;
  onAddNote: (passage: Passage) => void;
};

/** Appears below selected text. Must be inside the article, which must be "relative". */
export function SelectionToolbar({ articleRef, onHighlight, onAddNote }: SelectionToolbarProps) {
  const [selected, setSelected] = useState<Selected | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    function onChange() {
      clearTimeout(timer);
      // Wait a moment, so the toolbar does not jump around while the user is selecting.
      timer = setTimeout(() => setSelected(readSelection(articleRef.current)), 200);
    }
    document.addEventListener("selectionchange", onChange);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("selectionchange", onChange);
    };
  }, [articleRef]);

  if (!selected) return null;

  function use(action: (passage: Passage) => void) {
    if (selected) action(selected.passage);
    window.getSelection()?.removeAllRanges();
    setSelected(null);
  }

  const button =
    "flex items-center gap-1.5 whitespace-nowrap px-3 py-2 text-label hover:bg-background";
  return (
    <div
      role="toolbar"
      aria-label="Selected text"
      // Keep the text selected while clicking.
      onMouseDown={(event) => event.preventDefault()}
      style={{ top: selected.top, left: selected.left }}
      className="absolute z-10 flex divide-x divide-line overflow-hidden rounded-md border border-line-strong bg-surface font-sans"
    >
      <button type="button" className={button} onClick={() => use(onHighlight)}>
        <Highlighter aria-hidden="true" className="size-4" strokeWidth={1.75} />
        Highlight passage
      </button>
      <button type="button" className={button} onClick={() => use(onAddNote)}>
        <NotebookPen aria-hidden="true" className="size-4" strokeWidth={1.75} />
        Add note
      </button>
    </div>
  );
}

/** A passage is always inside one block. A longer selection is cut at the end of its first block. */
function readSelection(article: HTMLElement | null): Selected | null {
  const selection = window.getSelection();
  if (!article || !selection || selection.isCollapsed || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0).cloneRange();
  const start = range.startContainer;
  const element = start instanceof Element ? start : start.parentElement;
  const text = element?.closest<HTMLElement>("[data-text]");
  if (!text || !article.contains(text)) return null;
  if (!text.contains(range.endContainer)) range.setEnd(text, text.childNodes.length);

  const words = range.toString();
  if (!words.trim()) return null;
  const before = document.createRange();
  before.selectNodeContents(text);
  before.setEnd(range.startContainer, range.startOffset);
  // Leave out spaces around the words.
  const from = countCharacters(before.toString()) + countCharacters(words) - countCharacters(words.trimStart());

  const box = article.getBoundingClientRect();
  const lines = range.getClientRects();
  const lastLine = lines[lines.length - 1] ?? range.getBoundingClientRect();
  const left = Math.min(lastLine.left - box.left, box.width - TOOLBAR_WIDTH);
  return {
    passage: {
      position: Number(text.dataset.text),
      start_offset: from,
      end_offset: from + countCharacters(words.trim()),
    },
    top: lastLine.bottom - box.top + 8,
    left: Math.max(0, left),
  };
}
