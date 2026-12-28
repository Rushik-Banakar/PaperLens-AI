"use client";

import { LoaderCircle, Search, Waypoints } from "lucide-react";
import Link from "next/link";
import { type FormEvent, useCallback, useRef, useState } from "react";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote, INPUT } from "@/components/ui";
import {
  type FoundPaper,
  listPapers,
  type RelatedTo,
  type SearchDomain,
  type SearchFilters,
  searchPapers,
} from "@/lib/api";
import { addPage, DOMAINS, type Sort, SORTS, sortPapers, yearChoices } from "@/lib/discovery";
import { usePolled } from "@/lib/use-polled";
import { FoundPaperCard } from "./found-paper";
import { RelatedPapers } from "./related";

type Results = {
  question: string;
  papers: FoundPaper[];
  problems: string[];
  page: number;
  hasMore: boolean;
};

const NO_FILTERS: SearchFilters = { domain: "all", source: null, year_from: null, only_open: false };

export function Discover({ paperId }: { paperId?: string }) {
  const { explainError } = useSession();
  const [question, setQuestion] = useState("");
  const [filters, setFilters] = useState(NO_FILTERS);
  const [sort, setSort] = useState<Sort>("match");
  const [results, setResults] = useState<Results | null>(null);
  const [busy, setBusy] = useState<"" | "search" | "more">("");
  const [problem, setProblem] = useState("");
  const [center, setCenter] = useState<RelatedTo | null>(paperId ? { paper_id: paperId } : null);
  const latest = useRef(0); // Only the answer to the latest search counts.

  async function search(asked: string, chosen: SearchFilters, page = 1) {
    const number = ++latest.current;
    setBusy(page === 1 ? "search" : "more");
    setProblem("");
    try {
      const found = await searchPapers(asked, chosen, page);
      if (number !== latest.current) return;
      setResults((old) => ({
        question: asked,
        papers: page > 1 && old ? addPage(old.papers, found.papers) : found.papers,
        problems: found.problems,
        page,
        hasMore: found.has_more,
      }));
    } catch (error) {
      // Earlier results stay on the page.
      if (number === latest.current) setProblem(explainError(error));
    } finally {
      if (number === latest.current) setBusy("");
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim()) return;
    setCenter(null);
    void search(question.trim(), filters);
  }

  function change(changes: Partial<SearchFilters>) {
    const chosen = { ...filters, ...changes };
    setFilters(chosen);
    if (results && !center) void search(results.question, chosen);
  }

  function markAdded(added: FoundPaper, id: string) {
    setResults(
      (old) =>
        old && {
          ...old,
          papers: old.papers.map((paper) => (paper === added ? { ...paper, paper_id: id } : paper)),
        },
    );
  }

  function showRelated(paper: FoundPaper) {
    setCenter(paper.openalex_id ? { openalex_id: paper.openalex_id } : { arxiv_id: paper.arxiv_id! });
    window.scrollTo(0, 0);
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-headline">Discover Research</h1>
        <p className="text-secondary">Find papers on arXiv and OpenAlex, and add them to your library.</p>
      </header>

      <form onSubmit={submit} className="rounded-xl border border-line bg-surface p-4">
        <div className="flex gap-3">
          <input
            type="search"
            aria-label="What are you looking for?"
            placeholder="A topic, a method or a title"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={300}
            className={INPUT}
          />
          <Button type="submit" busy={busy === "search"} disabled={!question.trim()}>
            {busy !== "search" && (
              <Search aria-hidden="true" className="size-4" strokeWidth={1.75} />
            )}
            Search
          </Button>
        </div>
        <Filters filters={filters} onChange={change} />
        <p className="mt-3 text-label text-secondary">
          Your search words are sent to arXiv and OpenAlex, without your name. No AI service is used.
        </p>
      </form>

      {center ? (
        <RelatedPapers
          key={Object.values(center)[0]}
          center={center}
          backLabel={results ? "Back to the search results" : "Back"}
          onBack={() => setCenter(null)}
          onRelated={showRelated}
        />
      ) : (
        <>
          <ErrorNote>{problem}</ErrorNote>
          {problem && question.trim() && (
            <Button
              look="secondary"
              className="self-start"
              onClick={() => search(question.trim(), filters)}
            >
              Try again
            </Button>
          )}
          {busy === "search" && (
            <p role="status" className="flex items-center gap-2 text-secondary">
              <LoaderCircle aria-hidden="true" className="size-4 shrink-0 animate-spin" />
              Asking arXiv and OpenAlex. This takes a few seconds.
            </p>
          )}
          {results && (
            <div
              className={`flex flex-col gap-4 ${busy === "search" ? "opacity-60" : ""}`}
              aria-busy={busy === "search"}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p role="status" className="min-w-0 break-words text-small text-secondary">
                  {results.papers.length} papers for “{results.question}”
                </p>
                {results.papers.length > 1 && (
                  <label className="flex items-center gap-2 text-small text-secondary">
                    Sort this list
                    <select
                      value={sort}
                      onChange={(event) => setSort(event.target.value as Sort)}
                      className={`${INPUT} !w-auto`}
                    >
                      {Object.entries(SORTS).map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </div>
              {results.problems.map((text) => (
                <p key={text} className="rounded-md bg-highlight px-3 py-2 text-small">
                  {text} This list has only papers from the other source.
                </p>
              ))}
              <ul className="flex flex-col gap-4">
                {sortPapers(results.papers, sort).map((paper) => (
                  <FoundPaperCard
                    key={paper.link + paper.title}
                    paper={paper}
                    onAdded={(id) => markAdded(paper, id)}
                    onRelated={() => showRelated(paper)}
                  />
                ))}
              </ul>
              {results.papers.length === 0 && (
                <div className="rounded-xl border border-line bg-surface px-6 py-16 text-center">
                  <p className="text-title">No matching papers</p>
                  <p className="mt-2 text-secondary">Try fewer words or fewer filters.</p>
                  <Button look="secondary" className="mt-4" onClick={() => change(NO_FILTERS)}>
                    Remove all filters
                  </Button>
                </div>
              )}
              {results.hasMore && (
                <Button
                  look="secondary"
                  className="self-center"
                  busy={busy === "more"}
                  disabled={busy !== ""}
                  onClick={() => search(results.question, filters, results.page + 1)}
                >
                  Show more papers
                </Button>
              )}
            </div>
          )}
          {!results && busy === "" && <FromLibrary />}
        </>
      )}
    </div>
  );
}

type FiltersProps = {
  filters: SearchFilters;
  onChange: (changes: Partial<SearchFilters>) => void;
};

function Filters({ filters, onChange }: FiltersProps) {
  const [thisYear] = useState(() => new Date().getFullYear());
  const look = `${INPUT} !w-auto max-w-full`;
  return (
    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4">
      <select
        aria-label="Area"
        value={filters.domain}
        onChange={(event) => onChange({ domain: event.target.value as SearchDomain })}
        className={look}
      >
        {Object.entries(DOMAINS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      <select
        aria-label="Year"
        value={filters.year_from ?? ""}
        onChange={(event) => onChange({ year_from: Number(event.target.value) || null })}
        className={look}
      >
        <option value="">Any year</option>
        {yearChoices(thisYear).map(({ value, label }) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      <select
        aria-label="Source"
        value={filters.source ?? ""}
        onChange={(event) =>
          onChange({ source: (event.target.value || null) as SearchFilters["source"] })
        }
        className={look}
      >
        <option value="">arXiv and OpenAlex</option>
        <option value="arxiv">Only arXiv</option>
        <option value="openalex">Only OpenAlex</option>
      </select>
      <label className="flex items-center gap-2 px-2 text-small">
        <input
          type="checkbox"
          checked={filters.only_open}
          onChange={(event) => onChange({ only_open: event.target.checked })}
          className="size-4 accent-accent"
        />
        Free to read
      </label>
    </div>
  );
}

const never = () => false;

/** Before the first search: start from a paper that the user already has. */
function FromLibrary() {
  const load = useCallback(() => listPapers({ limit: 5 }), []);
  const { value } = usePolled(load, never);
  if (!value || value.items.length === 0) return null;
  return (
    <section
      aria-labelledby="library-heading"
      className="rounded-xl border border-line bg-surface"
    >
      <div className="p-4">
        <h2 id="library-heading" className="text-title">
          Start from a paper in your library
        </h2>
        <p className="mt-1 text-small text-secondary">
          See what it builds on, who cites it, and similar papers. Its title or arXiv number is sent
          to OpenAlex.
        </p>
      </div>
      <ul className="divide-y divide-line border-t border-line">
        {value.items.map((paper) => (
          <li key={paper.id} className="flex items-center justify-between gap-4 p-4">
            <span className="min-w-0 break-words text-sm font-medium">{paper.title}</span>
            <Link
              href={`/discover?paper=${paper.id}`}
              className={buttonClass("secondary", "shrink-0")}
            >
              <Waypoints aria-hidden="true" className="size-4" strokeWidth={1.75} />
              Related papers
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
