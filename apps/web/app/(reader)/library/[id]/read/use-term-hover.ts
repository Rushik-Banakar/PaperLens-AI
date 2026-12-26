"use client";

import { type RefObject, useEffect, useRef } from "react";
import type { Passage } from "./selection-toolbar";

/** What to explain, and where the card belongs. */
export type Subject = {
  term: string;
  /** Empty for concepts that do not come from the text. */
  position: number | null;
  anchor: Anchor;
  /** Set for words the user selected. Empty for marked terms. */
  passage?: Passage;
};
/** A place inside the article, in pixels from its top left corner. */
export type Anchor = { left: number; top: number; bottom: number };

const SHOW_SAVED_AFTER = 200;
const ASK_AI_AFTER = 600; // Only a deliberate stop on a term may use the AI quota.
const CLOSE_AFTER = 300; // Time to move the mouse from the term into the card.

type TermHoverOptions = {
  articleRef: RefObject<HTMLElement | null>;
  isSaved: (term: string) => boolean;
  canAskAi: boolean;
  onOpen: (subject: Subject, how: "hover" | "click") => void;
  /** The mouse has left both the term and the card. */
  onLeave: () => void;
};

/** Watches the marked terms ([data-term]) in the article: mouse, touch and keyboard. */
export function useTermHover(options: TermHoverOptions) {
  const latest = useRef(options);
  useEffect(() => {
    latest.current = options;
  });

  const { articleRef } = options;
  useEffect(() => {
    const article = articleRef.current;
    if (!article) return;
    let opening: ReturnType<typeof setTimeout> | undefined;
    let closing: ReturnType<typeof setTimeout> | undefined;

    function open(element: HTMLElement, how: "hover" | "click") {
      clearTimeout(opening);
      clearTimeout(closing);
      if (!article) return;
      latest.current.onOpen(
        {
          term: element.dataset.term ?? "",
          position: Number(element.closest<HTMLElement>("[data-text]")?.dataset.text),
          anchor: anchorOf(article, element.getClientRects()[0]),
        },
        how,
      );
    }

    function onOver(event: PointerEvent) {
      if (event.pointerType !== "mouse" || event.buttons > 0) return;
      const target = event.target as Element;
      clearTimeout(opening);
      if (target.closest("[data-explainer]")) return clearTimeout(closing);
      const element = target.closest<HTMLElement>("[data-term]");
      if (!element) {
        clearTimeout(closing);
        closing = setTimeout(() => latest.current.onLeave(), CLOSE_AFTER);
        return;
      }
      const { isSaved, canAskAi } = latest.current;
      const saved = isSaved(element.dataset.term ?? "");
      if (saved || canAskAi) {
        opening = setTimeout(() => open(element, "hover"), saved ? SHOW_SAVED_AFTER : ASK_AI_AFTER);
      }
    }

    function onOut(event: PointerEvent) {
      // Also when the mouse leaves the article itself.
      if (event.relatedTarget instanceof Node && article?.contains(event.relatedTarget)) return;
      clearTimeout(opening);
      clearTimeout(closing);
      closing = setTimeout(() => latest.current.onLeave(), CLOSE_AFTER);
    }

    function onClick(event: MouseEvent) {
      const element = (event.target as Element).closest<HTMLElement>("[data-term]");
      // The user may be selecting text that ends on a term.
      if (element && window.getSelection()?.isCollapsed !== false) open(element, "click");
    }

    function onKeyDown(event: KeyboardEvent) {
      const element = event.target as HTMLElement;
      if ((event.key !== "Enter" && event.key !== " ") || !element.dataset.term) return;
      event.preventDefault(); // A space would scroll the page.
      open(element, "click");
    }

    article.addEventListener("pointerover", onOver);
    article.addEventListener("pointerout", onOut);
    article.addEventListener("click", onClick);
    article.addEventListener("keydown", onKeyDown);
    return () => {
      clearTimeout(opening);
      clearTimeout(closing);
      article.removeEventListener("pointerover", onOver);
      article.removeEventListener("pointerout", onOut);
      article.removeEventListener("click", onClick);
      article.removeEventListener("keydown", onKeyDown);
    };
  }, [articleRef]);
}

export function anchorOf(article: HTMLElement, place: DOMRect): Anchor {
  const box = article.getBoundingClientRect();
  return {
    left: place.left - box.left,
    top: place.top - box.top,
    bottom: place.bottom - box.top,
  };
}
