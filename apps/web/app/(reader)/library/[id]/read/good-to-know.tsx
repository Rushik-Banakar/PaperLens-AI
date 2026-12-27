"use client";

import { type MouseEvent, useEffect, useRef, useState } from "react";
import { Section } from "@/components/explorer";
import { createNote, type Explanation, getConcepts } from "@/lib/api";
import { asNote, type Known, remember } from "@/lib/explanations";
import { ExplanationCard } from "./explanation-card";
import { useLevels } from "./use-levels";
import { anchorOf, type Subject } from "./use-term-hover";

/** Concepts to know first. Each opens the same card as a term in the reader. */
export function GoodToKnow({ paperId, names }: { paperId: string; names: string[] }) {
  const container = useRef<HTMLDivElement>(null);
  const [subject, setSubject] = useState<Subject | null>(null);
  const [levels, setStatuses] = useLevels([]);
  const [explanations, setExplanations] = useState<Known[]>([]);

  useEffect(() => {
    // Without the saved ones, the card asks the server, which also returns saved ones.
    getConcepts(paperId).then(
      ({ explanations: saved, statuses }) => {
        setExplanations(saved);
        setStatuses(statuses);
      },
      () => {},
    );
  }, [paperId, setStatuses]);

  useEffect(() => {
    if (!subject) return;
    const onKeyDown = (event: KeyboardEvent) => event.key === "Escape" && setSubject(null);
    const onPointerDown = (event: PointerEvent) => {
      if (!(event.target as Element).closest("[data-explainer]")) setSubject(null);
    };
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [subject]);

  function open(event: MouseEvent<HTMLButtonElement>, term: string) {
    if (!container.current) return;
    const anchor = anchorOf(container.current, event.currentTarget.getBoundingClientRect());
    setSubject({ term, position: null, anchor });
  }

  async function saveAsNote(explanation: Explanation): Promise<boolean> {
    try {
      await createNote({ paper_id: paperId, kind: "note", body: asNote(explanation) });
      return true;
    } catch {
      return false;
    }
  }

  return (
    <Section title="Good to know first">
      <div ref={container} className="relative">
        <ul className="flex flex-wrap gap-2">
          {names.map((concept) => (
            <li key={concept}>
              <button
                type="button"
                onClick={(event) => open(event, concept)}
                className="rounded bg-highlight px-3 py-1 text-left text-label hover:bg-line"
              >
                {concept}
              </button>
            </li>
          ))}
        </ul>
        {subject && (
          <ExplanationCard
            key={subject.term}
            paperId={paperId}
            subject={subject}
            articleRef={container}
            {...levels}
            explanations={explanations}
            takeFocus
            onExplained={(explanation, asked) =>
              setExplanations((all) => remember(all, explanation, asked))
            }
            onReported={(old) => setExplanations((all) => all.filter(({ id }) => id !== old.id))}
            onHidden={() => {}}
            onSave={saveAsNote}
            onGoTo={(position) =>
              window.location.assign(`/library/${paperId}/read#block-${position}`)
            }
            onClose={() => setSubject(null)}
          />
        )}
      </div>
    </Section>
  );
}
