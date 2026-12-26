"use client";

import { type RefObject, useEffect, useLayoutEffect, useState } from "react";
import { saveProgress } from "@/lib/api";
import { blockId } from "./article-body";

const SAVE_AFTER = 1_500; // Milliseconds without scrolling.
const HEADER_HEIGHT = 100; // The sticky header, and some space below it.

/** Scrolls to the start position, then follows and saves where the user is reading. */
export function useReadingPosition(
  paperId: string,
  articleRef: RefObject<HTMLElement | null>,
  startPosition: number,
): number {
  const [position, setPosition] = useState(startPosition);

  useLayoutEffect(() => {
    if (startPosition > 0) document.getElementById(blockId(startPosition))?.scrollIntoView();
  }, [startPosition]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let frame = 0;
    let latest = { position: startPosition, percent: 0 };
    let unsaved = false;

    function save() {
      clearTimeout(timer);
      if (!unsaved) return;
      unsaved = false;
      // Not worth disturbing the reader: the next scroll tries again.
      saveProgress(paperId, latest.position, latest.percent).catch(() => {});
    }

    function measure() {
      frame = 0;
      latest = findPosition(articleRef.current);
      unsaved = true;
      setPosition(latest.position);
      clearTimeout(timer);
      timer = setTimeout(save, SAVE_AFTER);
    }

    function onScroll() {
      frame ||= requestAnimationFrame(measure);
    }

    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", save);
    return () => {
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", save);
      cancelAnimationFrame(frame);
      save();
    };
  }, [paperId, articleRef, startPosition]);

  return position;
}

function findPosition(article: HTMLElement | null) {
  let position = 0;
  for (const element of article?.querySelectorAll<HTMLElement>("[data-block]") ?? []) {
    if (element.getBoundingClientRect().top > HEADER_HEIGHT) break;
    position = Number(element.dataset.block);
  }
  const { scrollHeight } = document.documentElement;
  const seen = (window.scrollY + window.innerHeight) / scrollHeight;
  return { position, percent: Math.min(100, Math.round(seen * 100)) };
}
