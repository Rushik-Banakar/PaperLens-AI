"use client";

import { ArrowLeft, Maximize2, NotebookPen, PanelLeft } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { PdfLink } from "@/components/pdf-link";
import { useSession } from "@/components/session";
import { buttonClass, ErrorNote, PageLoading } from "@/components/ui";
import {
  type Article,
  createNote,
  getArticle,
  listNotes,
  type NewNote,
  type Note,
} from "@/lib/api";
import { findPlace, splitArticle } from "@/lib/article";
import { describeSource } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";
import { ArticleBody, blockId, FrontMatter } from "./article-body";
import { ContentsPanel } from "./contents-panel";
import { NotesPanel } from "./notes-panel";
import { SelectionToolbar } from "./selection-toolbar";
import { useReadingPosition } from "./use-reading-position";

type Loaded = Article & { notes: Note[] };
const never = () => false;

export function ReaderPage({ id }: { id: string }) {
  const load = useCallback(async (): Promise<Loaded> => {
    const [article, notes] = await Promise.all([
      getArticle(id),
      listNotes({ paper_id: id, limit: 500 }),
    ]);
    return { ...article, notes: notes.items };
  }, [id]);
  const { value, problem } = usePolled(load, never);

  if (value) return <Reader article={value} savedNotes={value.notes} />;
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

function Reader({ article, savedNotes }: { article: Article; savedNotes: Note[] }) {
  const { paper, blocks } = article;
  const { explainError } = useSession();
  const [notes, setNotes] = useState(savedNotes);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [problem, setProblem] = useState("");
  const [contentsOpen, setContentsOpen] = useState(() => isWide(1024));
  const [notesOpen, setNotesOpen] = useState(() => isWide(1280));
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
  const [startPosition] = useState(linkedPlace ?? paper.read_position);
  const position = useReadingPosition(paper.id, articleRef, startPosition);
  useEffect(() => {
    if (linkedNote) {
      setSelectedId(linkedNote.id);
      window.history.replaceState(null, "", window.location.pathname);
    }
  }, [linkedNote]);

  useEffect(() => {
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      if (!isWide(1024)) setContentsOpen(false);
      if (!isWide(1280)) setNotesOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, []);

  function goTo(target: number) {
    document.getElementById(blockId(target))?.scrollIntoView();
    if (!isWide(1024)) setContentsOpen(false);
    if (!isWide(1280)) setNotesOpen(false);
  }

  function openNote(note: Pick<Note, "id">) {
    setSelectedId(note.id);
    setNotesOpen(true);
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

  const panelsOpen = contentsOpen || notesOpen;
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
            aria-pressed={!panelsOpen}
            onClick={() => {
              setContentsOpen(!panelsOpen);
              setNotesOpen(!panelsOpen);
            }}
            className={buttonClass("secondary", "max-lg:hidden")}
          >
            <Maximize2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Focus mode
          </button>
          <span className="ml-auto" />
          <PdfLink paperId={paper.id} className={buttonClass("secondary")}>
            <span className="hidden sm:inline">View Original </span>PDF
          </PdfLink>
          <button
            type="button"
            aria-expanded={notesOpen}
            onClick={() => setNotesOpen(!notesOpen)}
            className={buttonClass("secondary", "whitespace-nowrap")}
          >
            <NotebookPen aria-hidden="true" className="size-4" strokeWidth={1.75} />
            Notes{notes.length > 0 && ` (${notes.length})`}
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
              places={places}
              selectedId={selectedId}
              onOpenNote={(id) => openNote({ id })}
              onBookmark={(target) => add({ kind: "bookmark", position: target })}
            />
            <SelectionToolbar
              articleRef={articleRef}
              onHighlight={(passage) => add({ kind: "highlight", ...passage })}
              onAddNote={async (passage) => {
                const note = await add({ kind: "highlight", ...passage });
                if (note) openNote(note);
              }}
            />
          </article>
        </main>
        {problem && (
          <div className="fixed inset-x-4 bottom-4 z-40 mx-auto max-w-md">
            <ErrorNote>{problem}</ErrorNote>
          </div>
        )}
      </div>

      {notesOpen && (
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
          onClose={() => setNotesOpen(false)}
        />
      )}
    </div>
  );
}
