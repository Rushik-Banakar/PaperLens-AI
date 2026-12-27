"use client";

import { useEffect, useRef, useState } from "react";
import type { Problem } from "@/components/explorer";
import { type CodeGuidePart, type GuideStage, writeCodeGuide } from "@/lib/api";

export type Writing = { step: string; stage: GuideStage; seen: GuideStage[]; code: string };

/** Lets the agent write one guide at a time. It goes on while the user looks at other steps. */
export function useGuideWriter(
  paperId: string,
  toProblem: (error: unknown) => Problem,
  onDone: (guide: CodeGuidePart) => void,
) {
  const [writing, setWriting] = useState<Writing | null>(null);
  const [failed, setFailed] = useState<(Problem & { step: string }) | null>(null);
  const running = useRef<AbortController | null>(null);

  useEffect(() => () => running.current?.abort(), []);

  async function write(step: string, replace: boolean) {
    if (running.current) return;
    const controller = new AbortController();
    running.current = controller;
    setFailed(null);
    setWriting({ step, stage: "finding", seen: ["finding"], code: "" });
    try {
      await writeCodeGuide(
        paperId,
        step,
        replace,
        (event) => {
          if (event.type === "stage") {
            const { stage } = event;
            // Every correction writes the complete code again.
            const isNew = stage === "writing" || stage === "fixing";
            setWriting(
              (now) =>
                now && {
                  ...now,
                  stage,
                  seen: [...new Set([...now.seen, stage])],
                  code: isNew ? "" : now.code,
                },
            );
          } else if (event.type === "text") {
            setWriting((now) => now && { ...now, code: now.code + event.text });
          } else if (event.type === "done") {
            onDone(event.guide);
          } else {
            setFailed({ step, code: event.code, message: event.message });
          }
        },
        controller.signal,
      );
    } catch (error) {
      if (!controller.signal.aborted) setFailed({ step, ...toProblem(error) });
    } finally {
      running.current = null;
      setWriting(null);
    }
  }

  return { writing, failed, write, stop: () => running.current?.abort() };
}
