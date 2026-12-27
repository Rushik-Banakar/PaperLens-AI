"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { errorMessage, startDemo } from "@/lib/api";
import { DEMO_PAPERS, waitUntilAwake } from "@/lib/demo";
import { Button, ErrorNote } from "./ui";

/** Opens the demo with a guest account. */
export function StartDemo() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  // Wake the free server while the visitor is still reading.
  useEffect(() => void waitUntilAwake(), []);

  async function start() {
    setBusy(true);
    setProblem("");
    try {
      if (!(await waitUntilAwake())) throw new Error("asleep");
      await startDemo();
      router.push("/dashboard");
    } catch (error) {
      setProblem(errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <div className="mt-6 flex w-full max-w-lg flex-col items-center gap-3">
      <Button busy={busy} onClick={start}>
        Try the live demo
      </Button>
      {busy && (
        <p role="status" className="text-center text-small">
          Starting the free server. This can take half a minute if nobody was here recently.
        </p>
      )}
      <ErrorNote>{problem}</ErrorNote>
      <p className="text-pretty text-center text-small text-secondary">
        No account needed. Your questions and short passages of the demo papers go to an external AI
        service (Groq), so please do not enter anything private. Your demo is deleted after a day.
      </p>
    </div>
  );
}

export function DemoNote() {
  return (
    <p className="border-b border-line bg-highlight px-4 py-2 text-small md:px-6">
      <span className="font-medium">Online demo</span> with three ready papers and a small number of AI
      questions a day. It runs on free servers, so it can be slow. Adding your own papers works in the
      version you run yourself.
    </p>
  );
}

/** What the license of the demo papers (CC BY 4.0) asks for. */
export function DemoCredits() {
  return (
    <p className="text-small text-secondary">
      Demo papers:{" "}
      {DEMO_PAPERS.map(({ title, authors, arxiv }) => (
        <span key={arxiv}>
          <a
            href={`https://arxiv.org/abs/${arxiv}`}
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-ink"
          >
            {title}
          </a>{" "}
          ({authors}),{" "}
        </span>
      ))}
      used under{" "}
      <a
        href="https://creativecommons.org/licenses/by/4.0/"
        target="_blank"
        rel="noopener noreferrer"
        className="underline hover:text-ink"
      >
        CC BY 4.0
      </a>
      . We converted the PDFs into this reading view and added AI explanations. The authors have not
      checked or approved them.
    </p>
  );
}
