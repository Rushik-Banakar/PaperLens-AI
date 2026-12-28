"use client";

import Link from "next/link";
import { useState } from "react";
import { useSession } from "@/components/session";
import { Button, ErrorNote } from "@/components/ui";
import { findConceptLinks, type GraphPaper } from "@/lib/api";
import { AI_REQUESTS_PER_DAY } from "@/lib/demo";

type LinkFinderProps = { papers: GraphPaper[]; onFound: () => void };

/** Shown until a concept is selected. */
export function LinkFinder({ papers, onFound }: LinkFinderProps) {
  const { profile, explainError } = useSession();
  const [reading, setReading] = useState<string | null>(null);
  const [result, setResult] = useState("");
  const [problem, setProblem] = useState("");
  const waiting = papers.filter((paper) => paper.can_link);

  async function find(paper: GraphPaper) {
    setReading(paper.paper_id);
    setProblem("");
    setResult("");
    try {
      const { found } = await findConceptLinks(paper.paper_id);
      setResult(
        found === 0
          ? `No clear connections were found in “${paper.title}”.`
          : `${found} ${found === 1 ? "connection was" : "connections were"} found in “${paper.title}”. Select a concept to see the sentence.`,
      );
      onFound();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setReading(null);
    }
  }

  return (
    <div className="flex flex-col gap-6 p-5">
      <div>
        <h2 className="text-title">Select a concept</h2>
        <p className="mt-1 text-secondary">
          You then see what it means, what to learn first and where your papers use it.
        </p>
      </div>
      {result && (
        <p role="status" className="break-words rounded-md bg-highlight px-3 py-2 text-small">
          {result}
        </p>
      )}
      <ErrorNote>{problem}</ErrorNote>
      {waiting.length > 0 && (
        <section aria-labelledby="links-heading" className="border-t border-line pt-5">
          <h2 id="links-heading" className="text-title">
            Find more connections
          </h2>
          <p className="mt-1 text-small text-secondary">
            The AI reads sentences of a paper that mention two concepts. This takes 1 of your {AI_REQUESTS_PER_DAY} AI
            requests per day.
          </p>
          {profile.external_ai_consent ? (
            <ul className="mt-3 flex flex-col gap-3">
              {waiting.map((paper) => (
                <li
                  key={paper.paper_id}
                  className="flex flex-col items-start gap-2 rounded-md border border-line p-3"
                >
                  <span className="break-words text-label">{paper.title}</span>
                  <Button
                    look="secondary"
                    busy={reading === paper.paper_id}
                    disabled={reading !== null}
                    onClick={() => find(paper)}
                  >
                    Find Connections
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-small">
              First allow AI features in{" "}
              <Link href="/settings" className="underline">
                Settings
              </Link>
              .
            </p>
          )}
        </section>
      )}
    </div>
  );
}
