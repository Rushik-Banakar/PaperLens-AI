"use client";

import { Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { AnswerText } from "@/components/answer-text";
import { useSession } from "@/components/session";
import { Button, ErrorNote, INPUT } from "@/components/ui";
import {
  askAcrossPapers,
  type ComparedPaper,
  type Comparison,
  type ComparisonQuestion,
} from "@/lib/api";
import { nameOf, placeLink } from "@/lib/comparisons";
import { Places } from "./places";

type QuestionsProps = {
  comparison: Comparison;
  /** Leave it out to only show the earlier questions. */
  onAnswer?: (question: ComparisonQuestion) => void;
};

export function Questions({ comparison, onAnswer }: QuestionsProps) {
  const { explainError } = useSession();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const { papers, questions } = comparison;
  const canAsk = onAnswer && papers.some(({ paper_id }) => paper_id);

  async function send(event: FormEvent) {
    event.preventDefault();
    const words = question.trim();
    if (!words || !onAnswer) return;
    setBusy(true);
    setProblem("");
    try {
      onAnswer(await askAcrossPapers(comparison.id, words));
      setQuestion("");
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      id="questions"
      aria-labelledby="questions-heading"
      className="flex scroll-mt-20 flex-col gap-4 rounded-xl border border-line bg-surface p-6"
    >
      <div>
        <h2 id="questions-heading" className="text-title">
          Ask across these papers
        </h2>
        <p className="mt-1 text-small text-secondary">
          The AI gets the best passages of each paper. Your other papers are not searched.
        </p>
      </div>
      {questions.map((asked) => (
        <QuestionView key={asked.id} asked={asked} papers={papers} />
      ))}
      <ErrorNote>{problem}</ErrorNote>
      {canAsk && (
        <form onSubmit={send} className="flex flex-col gap-3 sm:flex-row">
          <input
            aria-label="Your question"
            placeholder="For example: How do these papers train their models?"
            maxLength={1000}
            value={question}
            readOnly={busy}
            onChange={(event) => setQuestion(event.target.value)}
            className={INPUT}
          />
          <Button type="submit" busy={busy} disabled={question.trim().length < 2}>
            {!busy && <Send aria-hidden="true" className="size-4" strokeWidth={1.75} />}
            {busy ? "Reading" : "Ask"}
          </Button>
        </form>
      )}
    </section>
  );
}

function QuestionView({ asked, papers }: { asked: ComparisonQuestion; papers: ComparedPaper[] }) {
  const router = useRouter();
  const { text, was_found, sources, not_cited } = asked.answer;
  return (
    <article className="flex flex-col gap-3 border-t border-line pt-4">
      <h3 className="break-words font-medium">{asked.question}</h3>
      {!was_found && (
        <p className="self-start rounded-md bg-highlight px-3 py-2 text-label">
          Not answered in the passages that the AI read
        </p>
      )}
      <div className="flex flex-col gap-2">
        <AnswerText
          text={text}
          sources={sources.map((source) => ({
            ...source,
            quote: `${nameOf(papers, source.paper)}: ${source.quote}`,
          }))}
          onGoTo={(source) => {
            const link = placeLink(papers, source);
            if (link) router.push(link);
          }}
        />
      </div>
      <Places
        // Two marks can belong to the same place.
        places={sources.filter(
          (source, index) =>
            sources.findIndex(
              (other) => other.paper === source.paper && other.position === source.position,
            ) === index,
        )}
        papers={papers}
      />
      {not_cited.length > 0 && (
        <p className="break-words text-small text-secondary">
          This answer names no passage from: {not_cited.map((n) => nameOf(papers, n)).join(", ")}
        </p>
      )}
    </article>
  );
}
