"use client";

import { useEffect, useRef, useState } from "react";
import { useSession } from "@/components/session";
import { ApiError, type Comparison, getComparison, summarize, writeComparison } from "@/lib/api";
import { findMissing } from "@/lib/comparisons";

const LONGEST_WAIT = 90; // Seconds. A longer wait means that the quota of the day is used up.
const MAX_WAITS = 12;

/**
 * Writes the missing summaries one after the other, and then the comparison. Each step is saved,
 * so it can continue later. When the free AI quota is used up for a minute, it waits.
 */
export function useWriting(comparison: Comparison, onChange: (comparison: Comparison) => void) {
  const { explainError } = useSession();
  const [step, setStep] = useState(""); // Empty when nothing is being written.
  const [isWaiting, setIsWaiting] = useState(false);
  const [problem, setProblem] = useState<{ code: string; message: string } | null>(null);
  const isOpen = useRef(true);
  useEffect(() => {
    isOpen.current = true;
    return () => {
      isOpen.current = false; // Do not start further steps after leaving the page.
    };
  }, []);

  async function write(replace: boolean) {
    let waits = 0;

    async function patiently<T>(action: () => Promise<T>): Promise<T> {
      for (;;) {
        try {
          return await action();
        } catch (error) {
          const seconds =
            error instanceof ApiError && error.code === "AI_QUOTA_USED" ? error.retryAfter : null;
          if (seconds === null || seconds > LONGEST_WAIT || ++waits > MAX_WAITS) throw error;
          if (!isOpen.current) throw error;
          setIsWaiting(true);
          await new Promise((resolve) => setTimeout(resolve, (seconds + 1) * 1000));
          setIsWaiting(false);
          if (!isOpen.current) throw error;
        }
      }
    }

    setProblem(null);
    try {
      const missing = findMissing(comparison.papers);
      const total = missing.length + 1;
      for (const [index, { paper, part }] of missing.entries()) {
        if (!isOpen.current) return;
        setStep(`Step ${index + 1} of ${total}: summarizing ${paper.name}`);
        await patiently(() => summarize(paper.paper_id!, part, false));
        const latest = await getComparison(comparison.id);
        if (!isOpen.current) return;
        onChange(latest);
      }
      setStep(`Step ${total} of ${total}: comparing the papers`);
      onChange(await patiently(() => writeComparison(comparison.id, replace)));
    } catch (error) {
      if (!isOpen.current) return;
      setProblem({
        code: error instanceof ApiError ? error.code : "",
        message: explainError(error),
      });
    } finally {
      setStep("");
      setIsWaiting(false);
    }
  }

  return { step, isWaiting, problem, write };
}
