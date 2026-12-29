"use client";

import { ArrowUpRight, ExternalLink, FolderGit2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { type Problem, Progress, Section } from "@/components/explorer";
import { PlaceLink } from "@/components/place-link";
import { Button, buttonClass } from "@/components/ui";
import {
  type CodeGuide,
  findRepositories,
  type RepositoriesPart,
  type Repository,
} from "@/lib/api";
import { NO_PAGE } from "@/lib/article";
import { describePlace } from "@/lib/chat";
import { figureHash } from "@/lib/figures";

const LINK = buttonClass("secondary", "!px-3 !py-1 !text-label");

type SidePanelProps = {
  paperId: string;
  guide: CodeGuide | undefined;
  repositories: RepositoriesPart | null;
  toProblem: (error: unknown) => Problem;
  onFound: (part: RepositoriesPart) => void;
};

export function SidePanel({ paperId, guide, repositories, toProblem, onFound }: SidePanelProps) {
  return (
    <aside aria-label="In the paper and on GitHub" className="bg-surface">
      {guide && guide.equations.length > 0 && (
        <Section title="Related equations">
          <ul className="flex flex-col items-start gap-2">
            {guide.equations.map((equation) => (
              <li key={equation.position}>
                <Link href={`/library/${paperId}/read#block-${equation.position}`} className={LINK}>
                  {equation.number ? `Equation (${equation.number})` : "Equation"} ·{" "}
                  {describePlace(equation)}
                  <ArrowUpRight aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}
      {guide && guide.figures.length > 0 && (
        <Section title="Related figures">
          <ul className="flex flex-col items-start gap-2">
            {guide.figures.map((figure) => (
              <li key={figure.position}>
                <Link
                  href={`/library/${paperId}/figures${figureHash(figure.position)}`}
                  className={LINK}
                >
                  {figure.label}
                  {figure.page !== NO_PAGE && ` · p. ${figure.page}`}
                  <ArrowUpRight aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}
      <OfficialCode
        paperId={paperId}
        repositories={repositories}
        toProblem={toProblem}
        onFound={onFound}
      />
      <Section title="Questions?">
        <p className="text-small text-secondary">
          Ask the assistant in the reader. It answers with passages from the paper.
        </p>
        <Link href={`/library/${paperId}/read`} className={`${LINK} mt-3`}>
          Open the Reader
        </Link>
      </Section>
    </aside>
  );
}

type OfficialCodeProps = Omit<SidePanelProps, "guide">;

function OfficialCode({ paperId, repositories, toProblem, onFound }: OfficialCodeProps) {
  const [isLooking, setIsLooking] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  async function look() {
    setIsLooking(true);
    setProblem(null);
    try {
      onFound(await findRepositories(paperId));
    } catch (error) {
      setProblem(toProblem(error));
    } finally {
      setIsLooking(false);
    }
  }

  const items = repositories?.content.items ?? [];
  const official = items.filter((item) => item.is_official);
  const others = items.filter((item) => !item.is_official);
  return (
    <Section title="Official code">
      {isLooking || problem ? (
        <Progress
          waiting={isLooking ? "Asking arXiv and GitHub..." : ""}
          problem={problem}
          onRetry={look}
        />
      ) : !repositories ? (
        <>
          <p className="mb-3 text-small text-secondary">
            Looks for links to GitHub in the paper and on its arXiv page, and asks GitHub if they
            exist. This needs no AI.
          </p>
          <Button look="secondary" onClick={look}>
            <FolderGit2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Find Official Code
          </Button>
        </>
      ) : (
        <div className="flex flex-col gap-4">
          {official.length === 0 && (
            <p className="text-small">
              No official code found. The authors may still have published it somewhere else.
            </p>
          )}
          {official.map((item) => (
            <RepositoryCard key={item.name} paperId={paperId} item={item} />
          ))}
          {others.length > 0 && (
            <div className="flex flex-col gap-3">
              <h4 className="text-label text-secondary">Also mentioned, perhaps not by the authors</h4>
              {others.map((item) => (
                <RepositoryCard key={item.name} paperId={paperId} item={item} />
              ))}
            </div>
          )}
          <button
            type="button"
            onClick={look}
            className="self-start text-label text-secondary underline hover:text-ink"
          >
            Look again
          </button>
        </div>
      )}
    </Section>
  );
}

function RepositoryCard({ paperId, item }: { paperId: string; item: Repository }) {
  const facts = [
    item.stars !== null && `${item.stars.toLocaleString("en")} stars`,
    item.license,
    item.is_archived && "No longer maintained",
  ].filter(Boolean);
  return (
    <div className="rounded-lg border border-line p-3">
      {item.state === "missing" ? (
        <p className="break-all font-medium">{item.name}</p>
      ) : (
        <a
          href={item.url}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-start justify-between gap-2 font-medium hover:underline"
        >
          <span className="min-w-0 break-all">{item.name}</span>
          <ExternalLink
            aria-label="Opens GitHub"
            className="mt-1 size-3.5 shrink-0 text-secondary"
            strokeWidth={1.75}
          />
        </a>
      )}
      {item.description && <p className="mt-1 break-words text-small">{item.description}</p>}
      {facts.length > 0 && <p className="mt-1 text-label text-secondary">{facts.join(" · ")}</p>}
      {item.state !== "found" && (
        <p className="mt-1 text-small text-error-ink">
          {item.state === "missing"
            ? "GitHub does not know this address. It may be private, deleted, or read wrongly from the PDF."
            : "GitHub did not answer, so this link is not checked."}
        </p>
      )}
      <p className="mt-2 border-l-2 border-line pl-2 text-label text-secondary">
        “{item.quote}”
        <span className="mt-0.5 block">
          {item.place ? <PlaceLink paperId={paperId} place={item.place} /> : "From the arXiv page"}
        </span>
      </p>
    </div>
  );
}
