"use client";

import { ArrowUpRight, BookOpen, Network } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useCallback, useState } from "react";
import { useSession } from "@/components/session";
import { Button, ErrorNote } from "@/components/ui";
import {
  type ConceptConnection,
  type ConceptDetail,
  type ConceptStatus,
  type Explanation,
  explain,
  getConcept,
  type LearningPath,
  setConceptStatus,
} from "@/lib/api";
import { describePlace } from "@/lib/chat";
import { capitalize, STATUSES } from "@/lib/graph";
import { usePolled } from "@/lib/use-polled";
import { StatusLabel } from "./status-label";

const never = () => false;

type ConceptPanelProps = {
  conceptKey: string;
  isCenter: boolean;
  onSelect: (key: string) => void;
  onShowAround: (key: string) => void;
  onChanged: () => void;
};

export function ConceptPanel(props: ConceptPanelProps) {
  const { conceptKey, isCenter, onSelect, onShowAround, onChanged } = props;
  const load = useCallback(() => getConcept(conceptKey), [conceptKey]);
  const { value: concept, problem, reload } = usePolled(load, never);

  function refresh() {
    reload();
    onChanged();
  }

  if (!concept) {
    return (
      <div className="p-5">
        <ErrorNote>{problem}</ErrorNote>
        {!problem && <p role="status">Loading the concept</p>}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-5 p-5">
      <header className="flex flex-col gap-2">
        <div className="flex items-start justify-between gap-3 text-small text-secondary">
          <span>{concept.subject}</span>
          <StatusLabel status={concept.status} />
        </div>
        <h2 className="break-words text-headline">{capitalize(concept.name)}</h2>
        {concept.meaning ? (
          <p className="break-words">{concept.meaning}</p>
        ) : (
          <p className="text-secondary">We have no short explanation of this concept yet.</p>
        )}
        {concept.is_meaning_by_ai && (
          <p className="self-start rounded bg-highlight px-2 py-1 text-label">Written by AI</p>
        )}
        {!isCenter && (
          <Button
            look="secondary"
            className="self-start"
            onClick={() => onShowAround(concept.key)}
          >
            <Network aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Show What Is Around It
          </Button>
        )}
      </header>

      <Understanding concept={concept} onChanged={refresh} />
      <Connections title="Understand first" list={concept.needs} onSelect={onSelect} />
      <Connections title="Leads to" list={concept.leads_to} onSelect={onSelect} />
      <Connections title="Related" list={concept.related} onSelect={onSelect} />
      <PathView path={concept.path} name={capitalize(concept.name)} onSelect={onSelect} />

      {concept.papers.length > 0 ? (
        <Part title="In your papers">
          <ul className="flex flex-col gap-2">
            {concept.papers.map((paper) => (
              <li key={paper.paper_id}>
                <Link
                  href={`/library/${paper.paper_id}/read#block-${paper.position}`}
                  className="flex items-center justify-between gap-3 rounded-md border border-line bg-background p-3 hover:border-line-strong"
                >
                  <span className="min-w-0">
                    <span className="block break-words text-label">{paper.title}</span>
                    <span className="block break-words font-mono text-label text-secondary">
                      {describePlace(paper)} · {paper.count}×
                    </span>
                  </span>
                  <ArrowUpRight aria-hidden="true" className="size-4 shrink-0" strokeWidth={1.75} />
                </Link>
              </li>
            ))}
          </ul>
        </Part>
      ) : (
        <p className="border-t border-line pt-5 text-small text-secondary">
          Your papers do not mention this concept.
        </p>
      )}
      {concept.papers.length > 0 && <Explain concept={concept} onExplained={refresh} />}
    </div>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2 border-t border-line pt-5">
      <h3 className="text-title">{title}</h3>
      {children}
    </section>
  );
}

function Understanding({ concept, onChanged }: { concept: ConceptDetail; onChanged: () => void }) {
  const { explainError } = useSession();
  const [saving, setSaving] = useState<ConceptStatus | null>(null);
  const [problem, setProblem] = useState("");

  async function choose(status: ConceptStatus) {
    setSaving(status);
    setProblem("");
    try {
      await setConceptStatus(concept.key, status);
      onChanged();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setSaving(null);
    }
  }

  return (
    <Part title="How well do you know it?">
      <div className="grid grid-cols-3 gap-2">
        {STATUSES.map(([status, label]) => (
          <button
            key={status}
            type="button"
            aria-pressed={concept.status === status}
            disabled={saving !== null}
            onClick={() => choose(status)}
            className={`rounded-md border px-1 py-2 text-label disabled:opacity-60 ${
              concept.status === status
                ? "border-accent bg-highlight"
                : "border-line text-secondary hover:border-line-strong hover:text-ink"
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      <p className="text-small text-secondary">Only you change this. Reading does not count.</p>
      <ErrorNote>{problem}</ErrorNote>
    </Part>
  );
}

type ConnectionsProps = {
  title: string;
  list: ConceptConnection[];
  onSelect: (key: string) => void;
};

function Connections({ title, list, onSelect }: ConnectionsProps) {
  if (list.length === 0) return null;
  const withProof = list.filter(({ origin }) => origin !== "list");
  const known = list.filter(({ origin }) => origin === "list");
  return (
    <Part title={title}>
      {known.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {known.map(({ concept }) => (
            <li key={concept.key} className="max-w-full">
              <ConceptButton name={concept.name} onClick={() => onSelect(concept.key)} />
            </li>
          ))}
        </ul>
      )}
      {withProof.map(({ concept, origin, proofs }) => (
        <div key={concept.key} className="flex flex-col items-start gap-1">
          <ConceptButton name={concept.name} onClick={() => onSelect(concept.key)} />
          {proofs.slice(0, 2).map((proof) =>
            origin === "paper" ? (
              <blockquote key={proof.text} className="border-l-2 border-line-strong pl-3 text-small">
                <p className="break-words">“{proof.text}”</p>
                <Link
                  href={`/library/${proof.paper_id}/read#block-${proof.position}`}
                  className="break-words text-label text-secondary underline"
                >
                  {proof.title}, {describePlace(proof)}
                </Link>
              </blockquote>
            ) : (
              <p key={proof.text} className="break-words text-small">
                {proof.text}
              </p>
            ),
          )}
          <span className="text-label text-secondary">
            {origin === "paper"
              ? "The AI read this connection in the sentence"
              : "Suggested by AI, without a source"}
          </span>
        </div>
      ))}
    </Part>
  );
}

function ConceptButton({ name, onClick }: { name: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="max-w-full break-words rounded-md border border-line bg-background px-3 py-1 text-left text-label hover:border-line-strong"
    >
      {capitalize(name)}
    </button>
  );
}

type PathViewProps = { path: LearningPath; name: string; onSelect: (key: string) => void };

function PathView({ path, name, onSelect }: PathViewProps) {
  const isUncertain = path.steps.some((step) => !step.is_certain);
  if (path.steps.length < 2) {
    if (path.skipped.length === 0) return null;
    return (
      <Part title="Your learning path">
        <p>You already understand what comes before {name}. You can start with it now.</p>
      </Part>
    );
  }
  return (
    <Part title="Your learning path">
      <ol className="flex flex-col gap-2">
        {path.steps.map(({ concept, reason, is_certain }, index) => (
          <li key={concept.key} className="flex gap-3">
            <span className="w-5 shrink-0 text-right text-small text-secondary">{index + 1}.</span>
            <span className="min-w-0">
              <button
                type="button"
                onClick={() => onSelect(concept.key)}
                className="break-words text-left font-medium hover:underline"
              >
                {capitalize(concept.name)}
              </button>
              <span className="block break-words text-small text-secondary">
                {reason ? `for ${reason}` : "your goal"}
                {!is_certain && " · suggested by AI"}
              </span>
            </span>
          </li>
        ))}
      </ol>
      {path.skipped.length > 0 && (
        <p className="break-words text-small text-secondary">
          Left out, because you understand them: {path.skipped.join(", ")}
        </p>
      )}
      {isUncertain && (
        <p className="text-small text-secondary">
          Steps that the AI suggested have no source. Skip them if they do not help you.
        </p>
      )}
      {path.loops.map(([first, then]) => (
        <p key={first + then} className="break-words text-small text-secondary">
          {capitalize(first)} and {then} seem to need each other, so their order is not certain.
        </p>
      ))}
    </Part>
  );
}

function Explain({ concept, onExplained }: { concept: ConceptDetail; onExplained: () => void }) {
  const { profile, explainError } = useSession();
  const [explanation, setExplanation] = useState<Explanation | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const paper = concept.papers[0];

  async function start() {
    setBusy(true);
    setProblem("");
    try {
      setExplanation(
        await explain({
          paper_id: paper.paper_id,
          term: concept.name,
          position: paper.position,
          depth: profile.proficiency ?? "intermediate",
        }),
      );
      onExplained();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Part title="Explained with your paper">
      {explanation ? (
        <div className="flex flex-col gap-2 break-words">
          <p>{explanation.definition}</p>
          {explanation.role && (
            <p>
              <strong>In {paper.title}: </strong>
              {explanation.role}
            </p>
          )}
          {explanation.example && (
            <p>
              <strong>Example: </strong>
              {explanation.example}
            </p>
          )}
          <p className="self-start rounded bg-highlight px-2 py-1 text-label">
            Written by AI · Not original author text
          </p>
        </div>
      ) : (
        <>
          <p className="text-small text-secondary">
            The AI explains it with passages from “{paper.title}”. A new explanation takes 1 AI
            request.
          </p>
          <Button className="self-start" busy={busy} onClick={start}>
            {!busy && <BookOpen aria-hidden="true" className="size-4" strokeWidth={1.75} />}
            Explain Concept
          </Button>
        </>
      )}
      <ErrorNote>{problem}</ErrorNote>
    </Part>
  );
}
