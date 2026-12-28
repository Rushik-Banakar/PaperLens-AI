"use client";

import { ArrowLeft, Maximize2, MessageSquare, NotebookPen, PanelLeft } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { PdfLink } from "@/components/pdf-link";
import { useSession } from "@/components/session";
import { ThemeButton } from "@/components/theme-button";
import { buttonClass, ErrorNote, PageLoading } from "@/components/ui";
import {
  type Article,
  type ArticleBlock,
  type Concepts,
  createNote,
  type Explanation,
  getArticle,
  getConcepts,
  listNotes,
  type NewNote,
  type Note,
  type SelectedPassage,
} from "@/lib/api";
import { findPlace, splitArticle } from "@/lib/article";
import { findSource } from "@/lib/chat";
import { asNote, findSaved, type Known, remember, termKey } from "@/lib/explanations";
import { describeSource } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";
import { ArticleBody, blockId, FrontMatter } from "./article-body";
import { AssistantPanel } from "./assistant-panel";
import { ContentsPanel } from "./contents-panel";
import { ExplanationCard } from "./explanation-card";
import { NotesPanel } from "./notes-panel";
import { SelectionToolbar } from "./selection-toolbar";
import { useChat } from "./use-chat";
import { useLevels } from "./use-levels";
import { useReadingPosition } from "./use-reading-position";
import { anchorOf, type Subject, useTermHover } from "./use-term-hover";

// Loaded when it is opened for the first time, because drawing formulas needs a large library.
const EquationPanel = dynamic(() =>
  import("./equation-panel").then(({ EquationPanel }) => EquationPanel),
);

type Loaded = Article & { notes: Note[]; concepts: Concepts };
const NO_CONCEPTS: Concepts = { marks: [], explanations: [], statuses: [] };
const never = () => false;

export function ReaderPage({ id }: { id: string }) {
  const load = useCallback(async (): Promise<Loaded> => {
    const [article, notes, concepts] = await Promise.all([
      getArticle(id),
      listNotes({ paper_id: id, limit: 500 }),
      // The article is still worth reading without marked terms.
      getConcepts(id).catch(() => NO_CONCEPTS),
    ]);
    return { ...article, notes: notes.items, concepts };
  }, [id]);
  const { value, problem } = usePolled(load, never);

  if (value) return <Reader article={value} savedNotes={value.notes} concepts={value.concepts} />;
  if (!problem) return <PageLoading />;
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 px-6">
      <ErrorNote>{problem}</ErrorNote>
      <Link href="/library" className={buttonClass("secondary")}>
        Return to Library
      </Link>
    </main>
  );
}

const isWide = (pixels: number) => window.matchMedia(`(min-width: ${pixels}px)`).matches;

type Side = "assistant" | "notes" | "equation";
type ReaderProps = { article: Article; savedNotes: Note[]; concepts: Concepts };

function Reader({ article, savedNotes, concepts }: ReaderProps) {
  const { paper, blocks } = article;
  const { profile, explainError } = useSession();
  const [notes, setNotes] = useState(savedNotes);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [problem, setProblem] = useState("");
  const [contentsOpen, setContentsOpen] = useState(() => isWide(1024));
  // The panel on the right. There is only space for one.
  const [side, setSide] = useState<Side | null>(() => (isWide(1280) ? "assistant" : null));
  const [lastSide, setLastSide] = useState<Side>("assistant"); // To leave the focus mode.
  const [expanded, setExpanded] = useState(false);
  const chat = useChat(paper.id);
  const [askAbout, setAskAbout] = useState<SelectedPassage | null>(null);
  const [equation, setEquation] = useState<ArticleBlock | null>(null);
  const articleRef = useRef<HTMLElement>(null);

  const { front, body } = useMemo(() => splitArticle(blocks, paper.title), [blocks, paper.title]);
  const places = useMemo(
    () => new Map(notes.map((note) => [note.id, findPlace(blocks, note)])),
    [blocks, notes],
  );

  // A link from "My Notes" ends with #note-<id>. Otherwise continue where the user stopped.
  const [linkedNote] = useState(() =>
    savedNotes.find((note) => window.location.hash === `#note-${note.id}`),
  );
  const linkedPlace = linkedNote ? places.get(linkedNote.id)?.position : undefined;
  // Links from a summary or from another paper end with #block-<position>.
  const [linkedBlock] = useState(() => /^#block-(\d+)$/.exec(window.location.hash)?.[1]);
  const [startPosition] = useState(
    linkedPlace ?? (linkedBlock ? Number(linkedBlock) : paper.read_position),
  );
  const position = useReadingPosition(paper.id, articleRef, startPosition);
  useEffect(() => {
    if (linkedNote) {
      setSelectedId(linkedNote.id);
      setSide("notes");
      window.history.replaceState(null, "", window.location.pathname);
    }
  }, [linkedNote]);

  const [terms, setTerms] = useState(concepts.marks);
  const [explanations, setExplanations] = useState<Known[]>(concepts.explanations);
  const [levels] = useLevels(concepts.statuses);
  const [subject, setSubject] = useState<Subject | null>(null);
  // A card that opened by hovering closes by itself, until the user clicks in it.
  const [pinned, setPinned] = useState(false);

  function openCard(next: Subject, how: "hover" | "click") {
    if (how === "hover" && pinned && subject) return;
    setPinned(how === "click");
    setSubject((now) => (isSame(now, next) ? now : next));
  }

  useTermHover({
    articleRef,
    isSaved: (term) =>
      findSaved(explanations, term, levels.chosenDepth ?? levels.levelOf(term)) !== undefined,
    canAskAi: profile.external_ai_consent,
    onOpen: openCard,
    onLeave: () => {
      if (!pinned) setSubject(null);
    },
  });

  useEffect(() => {
    if (!subject) return;
    function onPointerDown(event: PointerEvent) {
      const target = event.target as Element;
      if (target.closest("[data-explainer]")) setPinned(true);
      else if (!target.closest("[data-term]")) setSubject(null);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [subject]);

  async function saveExplanation(explanation: Explanation, inText: boolean): Promise<boolean> {
    const mark = terms.find(
      ({ term, position }) => term === subject?.term && position === subject.position,
    );
    const place =
      subject?.passage ??
      (mark && { position: mark.position, start_offset: mark.start, end_offset: mark.end });
    const body = asNote(explanation);
    const note = await add(
      inText && place ? { kind: "highlight", ...place, body } : { kind: "note", body },
    );
    return note !== null;
  }

  useEffect(() => {
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      if (subject) return setSubject(null);
      if (!isWide(1024)) setContentsOpen(false);
      if (!isWide(1280)) setSide(null);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [subject]);

  function goTo(target: number) {
    document.getElementById(blockId(target))?.scrollIntoView();
    if (!isWide(1024)) setContentsOpen(false);
    if (!isWide(1280)) setSide(null);
  }

  function toggle(panel: Side) {
    setSide(side === panel ? null : panel);
    setLastSide(panel);
  }

  function openNote(note: Pick<Note, "id">) {
    setSelectedId(note.id);
    setSide("notes");
    setLastSide("notes");
  }

  async function add(details: NewNote): Promise<Note | null> {
    setProblem("");
    try {
      const note = await createNote({ paper_id: paper.id, ...details });
      // The server returns the existing one if this place was already saved.
      setNotes((all) => [note, ...all.filter(({ id }) => id !== note.id)]);
      return note;
    } catch (error) {
      setProblem(explainError(error));
      return null;
    }
  }

  function show(panel: Side) {
    setSide(panel);
    setLastSide(panel);
  }

  /** Explains a concept in a card at the equation that needs it. */
  function openConcept(term: string, { position }: ArticleBlock) {
    goTo(position);
    const place = document.getElementById(blockId(position));
    if (!articleRef.current || !place) return;
    const anchor = anchorOf(articleRef.current, place.getBoundingClientRect());
    openCard({ term, position: null, anchor }, "click");
  }

  const panelsOpen = contentsOpen || side !== null;
  return (
    <div className="flex min-h-screen bg-surface">
      {contentsOpen && (
        <ContentsPanel
          paper={paper}
          blocks={body}
          position={position}
          onGoTo={goTo}
          onClose={() => setContentsOpen(false)}
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-14 items-center gap-2 border-b border-line bg-surface px-4 md:px-6">
          {!contentsOpen && (
            <Link href="/library" aria-label="Return to Library" className={buttonClass("quiet", "!px-2")}>
              <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Link>
          )}
          <button
            type="button"
            aria-label="Contents"
            aria-expanded={contentsOpen}
            onClick={() => setContentsOpen(!contentsOpen)}
            className={buttonClass("secondary", "!px-2")}
          >
            <PanelLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
          </button>
          <button
            type="button"
            aria-label="Focus mode"
            title="Focus mode"
            aria-pressed={!panelsOpen}
            onClick={() => {
              setContentsOpen(!panelsOpen);
              setSide(panelsOpen ? null : lastSide);
            }}
            className={buttonClass("secondary", "whitespace-nowrap max-2xl:!px-2.5 max-lg:hidden")}
          >
            <Maximize2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
            <span className="max-2xl:hidden">Focus mode</span>
          </button>
          <span className="ml-auto" />
          <ThemeButton />
          <PdfLink paperId={paper.id} className={buttonClass("secondary", "whitespace-nowrap !gap-1")}>
            <span className="max-2xl:hidden">View Original</span> PDF
          </PdfLink>
          <button
            type="button"
            aria-label="Notes"
            aria-expanded={side === "notes"}
            onClick={() => toggle("notes")}
            className={buttonClass("secondary", "whitespace-nowrap max-sm:!px-2.5")}
          >
            <NotebookPen aria-hidden="true" className="size-4" strokeWidth={1.75} />
            <span className="max-sm:hidden">Notes</span>
            {notes.length > 0 && `(${notes.length})`}
          </button>
          <button
            type="button"
            aria-label="Assistant"
            aria-expanded={side === "assistant"}
            onClick={() => toggle("assistant")}
            className={buttonClass("secondary", "max-sm:!px-2.5")}
          >
            <MessageSquare aria-hidden="true" className="size-4" strokeWidth={1.75} />
            <span className="max-sm:hidden">Assistant</span>
          </button>
        </header>

        <main className="px-5 py-10 sm:px-10">
          <article ref={articleRef} className="relative mx-auto max-w-3xl">
            <h1 className="break-words font-serif text-[32px] font-semibold leading-tight">
              {paper.title}
            </h1>
            <p className="mt-4 text-secondary">{paper.authors.join(", ") || describeSource(paper)}</p>
            {paper.arxiv_id && (
              <p className="mt-2 font-mono text-small text-secondary">arXiv:{paper.arxiv_id}</p>
            )}
            {paper.problem && (
              <p className="mt-6 rounded-md border border-line bg-background p-4 text-small">
                {paper.problem}{" "}
                <Link href={`/library/${paper.id}`} className="font-medium underline">
                  Paper details
                </Link>
              </p>
            )}
            <FrontMatter blocks={front} paperId={paper.id} />
            <hr className="my-8 border-line" />
            <ArticleBody
              paperId={paper.id}
              blocks={body}
              notes={notes}
              terms={terms}
              places={places}
              selectedId={selectedId}
              onOpenNote={(id) => openNote({ id })}
              onBookmark={(target) => add({ kind: "bookmark", position: target })}
              openEquation={side === "equation" ? (equation?.position ?? null) : null}
              onExplainEquation={(block) => {
                setEquation(block);
                show("equation");
              }}
            />
            <SelectionToolbar
              articleRef={articleRef}
              onExplain={(next) => openCard(next, "click")}
              onAsk={(passage) => {
                setAskAbout(passage);
                show("assistant");
              }}
              onHighlight={(passage) => add({ kind: "highlight", ...passage })}
              onAddNote={async (passage) => {
                const note = await add({ kind: "highlight", ...passage });
                if (note) openNote(note);
              }}
            />
            {subject && (
              <ExplanationCard
                key={`${subject.position} ${subject.term}`}
                paperId={paper.id}
                subject={subject}
                articleRef={articleRef}
                {...levels}
                explanations={explanations}
                takeFocus={pinned}
                onExplained={(explanation, asked) =>
                  setExplanations((all) => remember(all, explanation, asked))
                }
                onReported={(old) =>
                  setExplanations((all) => all.filter(({ id }) => id !== old.id))
                }
                onHidden={(hidden) => {
                  setTerms((all) => all.filter(({ term }) => termKey(term) !== termKey(hidden)));
                  setSubject(null);
                }}
                onSave={saveExplanation}
                onGoTo={(target) => {
                  setSubject(null);
                  goTo(target);
                }}
                onClose={() => setSubject(null)}
              />
            )}
          </article>
        </main>
        {problem && (
          <div className="fixed inset-x-4 bottom-4 z-40 mx-auto max-w-md">
            <ErrorNote>{problem}</ErrorNote>
          </div>
        )}
      </div>

      {side === "assistant" && (
        <AssistantPanel
          chat={chat}
          passage={askAbout}
          expanded={expanded}
          onPassage={setAskAbout}
          onExpand={setExpanded}
          onGoTo={(source) => {
            const target = findSource(blocks, source);
            if (target !== null) goTo(target);
          }}
          onSave={async (body) => (await add({ kind: "note", body })) !== null}
          onClose={() => setSide(null)}
        />
      )}
      {side === "equation" && equation && (
        <EquationPanel
          key={equation.position}
          paperId={paper.id}
          block={equation}
          section={sectionOf(blocks, equation)}
          canAsk={chat.stage === null}
          onAsk={(question) => {
            const passage = { position: equation.position, quote: equation.text.slice(0, 1500) };
            // If it fails, the user can ask again about the same equation.
            void chat.ask(question, "paper", passage).then((ok) => ok || setAskAbout(passage));
            show("assistant");
          }}
          onOpenConcept={(term) => openConcept(term, equation)}
          onGoTo={goTo}
          onSave={async (body) => (await add({ kind: "note", body })) !== null}
          onClose={() => setSide(null)}
        />
      )}
      {side === "notes" && (
        <NotesPanel
          paperId={paper.id}
          notes={notes}
          places={places}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onGoTo={goTo}
          onCreated={(note) => {
            setNotes((all) => [note, ...all]);
            setSelectedId(note.id);
          }}
          onChanged={(note) => setNotes((all) => all.map((old) => (old.id === note.id ? note : old)))}
          onDeleted={(note) => setNotes((all) => all.filter(({ id }) => id !== note.id))}
          onClose={() => setSide(null)}
        />
      )}
    </div>
  );
}

function sectionOf(blocks: ArticleBlock[], block: ArticleBlock): string {
  const isBefore = ({ kind, position }: ArticleBlock) =>
    kind === "heading" && position < block.position;
  return blocks.findLast(isBefore)?.text ?? "";
}

function isSame(a: Subject | null, b: Subject): boolean {
  return a?.term === b.term && a.position === b.position;
}
