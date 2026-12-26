"use client";

import { Highlighter, MessageSquare, NotebookPen, Sparkles } from "lucide-react";
import { type RefObject, useEffect, useState } from "react";
import type { SelectedPassage } from "@/lib/api";
import { countCharacters } from "@/lib/article";
import { anchorOf, type Subject } from "./use-term-hover";

export type Passage = { position: number; start_offset: number; end_offset: number };
type Selected = { passage: Passage; subject: Subject; top: number; left: number };

const TOOLBAR_WIDTH = 370;
const LONGEST_TO_EXPLAIN = 300; // Characters, like in the backend.
const LONGEST_TO_ASK = 1500;

type SelectionToolbarProps = {
  articleRef: RefObject<HTMLElement | null>;
  onExplain: (subject: Subject) => void;
  onAsk: (passage: SelectedPassage) => void;
  onHighlight: (passage: Passage) => void;
  onAddNote: (passage: Passage) => void;
};

/** Appears below selected text. Must be inside the article, which must be "relative". */
export function SelectionToolbar(props: SelectionToolbarProps) {
  const { articleRef, onExplain, onAsk, onHighlight, onAddNote } = props;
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

  const { passage, subject } = selected;
  function use(action: () => void) {
    action();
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
      {countCharacters(subject.term) <= LONGEST_TO_EXPLAIN && (
        <button type="button" className={button} onClick={() => use(() => onExplain(subject))}>
          <Sparkles aria-hidden="true" className="size-4" strokeWidth={1.75} />
          Explain
        </button>
      )}
      {countCharacters(subject.term) <= LONGEST_TO_ASK && (
        <button
          type="button"
          className={button}
          onClick={() => use(() => onAsk({ position: passage.position, quote: subject.term }))}
        >
          <MessageSquare aria-hidden="true" className="size-4" strokeWidth={1.75} />
          Ask
        </button>
      )}
      <button type="button" className={button} onClick={() => use(() => onHighlight(passage))}>
        <Highlighter aria-hidden="true" className="size-4" strokeWidth={1.75} />
        Highlight
      </button>
      <button type="button" className={button} onClick={() => use(() => onAddNote(passage))}>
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
  const position = Number(text.dataset.text);
  const passage = {
    position,
    start_offset: from,
    end_offset: from + countCharacters(words.trim()),
  };
  return {
    passage,
    subject: { term: words.trim(), position, anchor: anchorOf(article, lastLine), passage },
    top: lastLine.bottom - box.top + 8,
    left: Math.max(0, left),
  };
}
