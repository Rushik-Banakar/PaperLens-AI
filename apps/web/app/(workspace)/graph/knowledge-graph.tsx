"use client";

import { X } from "lucide-react";
import Link from "next/link";
import { type FormEvent, useCallback, useRef, useState } from "react";
import { Button, buttonClass, ErrorNote, INPUT } from "@/components/ui";
import { type ConceptGraph, type GraphFilters, getGraph } from "@/lib/api";
import { capitalize, STATUSES } from "@/lib/graph";
import { usePolled } from "@/lib/use-polled";
import { Canvas } from "./canvas";
import { ConceptPanel } from "./concept-panel";
import { LinkFinder } from "./link-finder";

const never = () => false;

export function KnowledgeGraph({ startWith }: { startWith: string | null }) {
  const [filters, setFilters] = useState<GraphFilters>({});
  const [selected, setSelected] = useState(startWith);
  const panel = useRef<HTMLElement>(null);
  const load = useCallback(() => getGraph(filters), [filters]);
  const { value: graph, problem, reload } = usePolled(load, never);

  const select = useCallback((key: string) => {
    setSelected(key);
    // On a small screen the panel is below the graph, where nobody would notice it.
    if (window.matchMedia("(max-width: 1023px)").matches) panel.current?.scrollIntoView();
  }, []);

  function showAround(key: string) {
    setFilters({ around: key });
    setSelected(key);
  }

  return (
    <div className="flex flex-col gap-4">
      <header className="flex flex-col gap-1">
        <h1 className="text-headline">Knowledge Graph</h1>
        <p className="text-secondary">
          The concepts in your papers, and what to understand first. Arrows lead from a concept to
          those that build on it.
        </p>
      </header>
      <ErrorNote>{problem}</ErrorNote>
      {!graph && !problem && <p role="status">Loading your concepts</p>}
      {graph?.papers.length === 0 && <NoPapers />}
      {graph && graph.papers.length > 0 && (
        <>
          <Toolbar graph={graph} filters={filters} onFilter={setFilters} onFind={showAround} />
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
            <section aria-label="Graph" className="flex min-w-0 flex-col gap-2">
              <div className="h-[60vh] min-h-96 overflow-hidden rounded-xl border border-line bg-surface lg:h-[calc(100vh-300px)]">
                {graph.concepts.length > 0 ? (
                  <Canvas graph={graph} selected={selected} onSelect={select} />
                ) : (
                  <p className="p-6 text-secondary">No concept matches these filters.</p>
                )}
              </div>
              <Legend shown={graph.concepts.length} total={graph.total} />
            </section>
            <aside
              ref={panel}
              aria-label="Selected concept"
              className="min-h-[80vh] rounded-xl border border-line bg-surface lg:h-[calc(100vh-300px)] lg:min-h-0 lg:overflow-y-auto"
            >
              {selected ? (
                <ConceptPanel
                  key={selected}
                  conceptKey={selected}
                  isCenter={filters.around === selected}
                  onSelect={select}
                  onShowAround={showAround}
                  onChanged={reload}
                />
              ) : (
                <LinkFinder papers={graph.papers} onFound={reload} />
              )}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}

function NoPapers() {
  return (
    <div className="rounded-xl border border-line bg-surface px-6 py-12 text-center">
      <p className="text-title">The graph is made from your papers</p>
      <p className="mt-2 text-secondary">Add a paper first. Its concepts then appear here.</p>
      <Link href="/library" className={buttonClass("secondary", "mt-4")}>
        Open library
      </Link>
    </div>
  );
}

type ToolbarProps = {
  graph: ConceptGraph;
  filters: GraphFilters;
  onFilter: (filters: GraphFilters) => void;
  onFind: (key: string) => void;
};

function Toolbar({ graph, filters, onFilter, onFind }: ToolbarProps) {
  const [search, setSearch] = useState("");
  const [isUnknown, setIsUnknown] = useState(false);
  const center = graph.names.find(({ key }) => key === filters.around);

  function find(event: FormEvent) {
    event.preventDefault();
    const words = search.trim().toLowerCase();
    if (!words) return;
    const match =
      graph.names.find(({ name }) => name.toLowerCase() === words) ??
      graph.names.find(({ name }) => name.toLowerCase().startsWith(words)) ??
      graph.names.find(({ name }) => name.toLowerCase().includes(words));
    setIsUnknown(!match);
    if (match) {
      onFind(match.key);
      setSearch("");
    }
  }

  // Filters choose from all papers, so they end the view around one concept.
  const change = (changes: GraphFilters) => onFilter({ ...filters, around: undefined, ...changes });

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-3">
        <form onSubmit={find} className="flex min-w-0 gap-2">
          <input
            type="search"
            list="concept-names"
            aria-label="Search concepts"
            placeholder="Search concepts"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className={`${INPUT} sm:!w-56`}
          />
          <datalist id="concept-names">
            {graph.names.map(({ key, name }) => (
              <option key={key} value={name} />
            ))}
          </datalist>
          <Button type="submit" look="secondary">
            Find
          </Button>
        </form>
        <select
          aria-label="Subject"
          value={filters.subject ?? ""}
          onChange={(event) => change({ subject: event.target.value })}
          className={`${INPUT} sm:!w-52`}
        >
          <option value="">All subjects</option>
          {graph.subjects.map((subject) => (
            <option key={subject}>{subject}</option>
          ))}
        </select>
        <select
          aria-label="Paper"
          value={filters.paper_id ?? ""}
          onChange={(event) => change({ paper_id: event.target.value })}
          className={`${INPUT} sm:!w-52`}
        >
          <option value="">All papers</option>
          {graph.papers.map(({ paper_id, title }) => (
            <option key={paper_id} value={paper_id}>
              {title}
            </option>
          ))}
        </select>
        <select
          aria-label="Your understanding"
          value={filters.status ?? ""}
          onChange={(event) => change({ status: event.target.value })}
          className={`${INPUT} sm:!w-44`}
        >
          <option value="">Any understanding</option>
          {STATUSES.map(([status, label]) => (
            <option key={status} value={status}>
              {label}
            </option>
          ))}
        </select>
        {center && (
          <Button look="secondary" onClick={() => onFilter({})}>
            <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Around: {capitalize(center.name)}
          </Button>
        )}
      </div>
      {isUnknown && (
        <p role="status" className="text-small text-secondary">
          No concept with this name was found.
        </p>
      )}
    </div>
  );
}

function Legend({ shown, total }: { shown: number; total: number }) {
  return (
    <div className="flex flex-wrap gap-x-6 gap-y-1 text-small text-secondary">
      <span className="flex items-center gap-2">
        <Line /> Learn this first
      </span>
      <span className="flex items-center gap-2">
        <Line dash="5 4" /> The same, but only suggested by AI
      </span>
      <span>Without an arrow: related to the selected concept</span>
      {total > shown && (
        <span>
          Showing the {shown} most important of {total} concepts
        </span>
      )}
    </div>
  );
}

function Line({ dash }: { dash?: string }) {
  return (
    <svg aria-hidden="true" width="28" height="4" className="text-line-strong">
      <line x1="0" y1="2" x2="28" y2="2" stroke="currentColor" strokeWidth="1.5" strokeDasharray={dash} />
    </svg>
  );
}
