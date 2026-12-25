"use client";

import { useCallback, useEffect, useState } from "react";
import { useSession } from "@/components/session";
import { ApiError } from "./api";

const FIRST_WAIT = 2_000;
const LONGEST_WAIT = 15_000;

/**
 * Loads something, and keeps loading it while it is still changing on the server.
 * "load" must stay the same function between renders (use useCallback).
 */
export function usePolled<T>(load: () => Promise<T>, isChanging: (value: T) => boolean) {
  const { explainError } = useSession();
  const [value, setValue] = useState<T | null>(null);
  const [problem, setProblem] = useState("");
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((number) => number + 1), []);

  useEffect(() => {
    let active = true; // False after leaving the page, so late answers are ignored.
    let timer: ReturnType<typeof setTimeout>;

    async function run(wait: number) {
      let again: boolean;
      try {
        const latest = await load();
        if (!active) return;
        setValue(latest);
        setProblem("");
        again = isChanging(latest);
      } catch (error) {
        if (!active) return;
        setProblem(explainError(error));
        // Only keep trying after temporary problems, such as a lost connection.
        again = error instanceof ApiError && (error.status === 0 || error.status >= 500);
      }
      if (again) timer = setTimeout(run, wait, Math.min(wait * 1.5, LONGEST_WAIT));
    }

    void run(FIRST_WAIT);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [load, isChanging, explainError, round]);

  return { value, problem, reload };
}
