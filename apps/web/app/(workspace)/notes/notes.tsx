"use client";

import { ArrowLeft, ArrowUpRight, Plus } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { NewNoteForm, NoteEditor } from "@/components/note-editor";
import { Button, ErrorNote, INPUT } from "@/components/ui";
import { listNotes, type Note } from "@/lib/api";
import { NOTE_LABELS } from "@/lib/notes";
import { formatDate } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";

const FILTERS = [
  { value: "", label: "All" },
  { value: "written", label: "With my text" },
  { value: "highlight", label: "Highlights" },
  { value: "bookmark", label: "Bookmarks" },
];
const PAGE_SIZE = 50;
const never = () => false;

export function NotesView() {
  const [typed, setTyped] = useState("");
  const [search, setSearch] = useState("");
  const [show, setShow] = useState("");
  const [limit, setLimit] = useState(PAGE_SIZE);
  // Keep the open note itself, so it stays visible when it no longer matches the search.
  const [open, setOpen] = useState<Note | "new" | null>(null);

  // Search after a short pause, not after every letter.
  useEffect(() => {
    const timer = setTimeout(() => setSearch(typed), 300);
    return () => clearTimeout(timer);
  }, [typed]);

  const load = useCallback(() => listNotes({ search, show, limit }), [search, show, limit]);
  const { value: notes, problem, reload } = usePolled(load, never);

  function openAndReload(next: Note | null) {
    setOpen(next);
    reload();
  }

  function update(note: Note) {
    // The user may have opened another note while this one was being saved.
    setOpen((now) => (now && now !== "new" && now.id === note.id ? note : now));
    reload();
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-headline">My Notes</h1>
          <p className="text-secondary">Your notes, highlights and bookmarks from every paper.</p>
        </div>
        <Button onClick={() => setOpen("new")}>
          <Plus aria-hidden="true" className="size-4" strokeWidth={1.75} />
          Create Note
        </Button>
      </header>
      <ErrorNote>{problem}</ErrorNote>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <section
          aria-label="List of notes"
          className={`rounded-xl border border-line bg-surface ${open ? "hidden lg:block" : ""}`}
        >
          <div className="flex flex-col gap-3 border-b border-line p-4">
            <input
              type="search"
              aria-label="Search notes"
              placeholder="Search notes..."
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
              maxLength={200}
              className={INPUT}
            />
            <div role="group" aria-label="Show" className="flex flex-wrap gap-1">
              {FILTERS.map(({ value, label }) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={show === value}
                  onClick={() => setShow(value)}
                  className={`rounded border px-2 py-1 text-label ${
                    show === value
                      ? "border-line bg-background"
                      : "border-transparent text-secondary hover:text-ink"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
          {!notes && !problem && (
            <p role="status" className="p-4">
              Loading your notes
            </p>
          )}
          {notes?.items.length === 0 && (
            <p className="px-6 py-12 text-center text-secondary">
              {search || show
                ? "No matching notes."
                : "No notes yet. Select text while reading a paper to save it here."}
            </p>
          )}
          <ul className="divide-y divide-line">
            {notes?.items.map((note) => {
              const active = open !== "new" && open?.id === note.id;
              return (
                <li key={note.id}>
                  <button
                    type="button"
                    aria-current={active || undefined}
                    onClick={() => setOpen(note)}
                    className={`block w-full p-4 text-left ${active ? "bg-highlight" : "hover:bg-background"}`}
                  >
                    <span className="flex justify-between gap-2 text-label text-secondary">
                      {NOTE_LABELS[note.kind]}
                      <span>{formatDate(note.updated_at)}</span>
                    </span>
                    <span className="mt-1 line-clamp-2 break-words text-sm font-medium">
                      {note.body || note.quote}
                    </span>
                    {note.paper_title && (
                      <span className="mt-1 block truncate text-small text-secondary">
                        {note.paper_title}
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
          {notes && notes.total > notes.items.length && limit < 500 && (
            <div className="border-t border-line p-3 text-center">
              <Button look="quiet" onClick={() => setLimit(limit + PAGE_SIZE)}>
                Show more
              </Button>
            </div>
          )}
        </section>

        <section
          aria-label="Open note"
          className={`rounded-xl border border-line bg-surface p-6 ${open ? "" : "hidden lg:block"}`}
        >
          {open && (
            <button
              type="button"
              onClick={() => setOpen(null)}
              className="mb-4 flex items-center gap-2 text-small text-secondary hover:text-ink lg:hidden"
            >
              <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
              All notes
            </button>
          )}
          {open === null && (
            <p className="py-12 text-center text-secondary">Choose a note to read or edit it.</p>
          )}
          {open === "new" && (
            <NewNoteForm onCreated={openAndReload} onCancel={() => setOpen(null)} />
          )}
          {open !== null && open !== "new" && (
            <NoteDetails
              key={open.id}
              note={open}
              onChanged={update}
              onDeleted={() => openAndReload(null)}
            />
          )}
        </section>
      </div>
    </div>
  );
}

type NoteDetailsProps = {
  note: Note;
  onChanged: (note: Note) => void;
  onDeleted: () => void;
};

function NoteDetails({ note, onChanged, onDeleted }: NoteDetailsProps) {
  const place = [note.section, note.page !== null && `Page ${note.page}`].filter(Boolean).join(" · ");
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-small text-secondary">
        <span>
          {NOTE_LABELS[note.kind]} · Last edited {formatDate(note.updated_at)}
        </span>
        {note.paper_id && (
          <Link
            href={`/library/${note.paper_id}/read${note.position === null ? "" : `#note-${note.id}`}`}
            className="inline-flex items-center gap-1 font-medium text-ink hover:underline"
          >
            {note.position === null ? "Open the paper" : "Return to original passage"}
            <ArrowUpRight aria-hidden="true" className="size-4" strokeWidth={1.75} />
          </Link>
        )}
      </div>
      {note.paper_title && (
        <div>
          <p className="break-words text-title">{note.paper_title}</p>
          <p className="break-words text-small text-secondary">
            {place}
            {!note.paper_id && `${place && " · "}This paper was deleted`}
          </p>
        </div>
      )}
      {note.quote && (
        <blockquote className="break-words border-l-2 border-line-strong pl-4 font-serif text-lg leading-relaxed">
          {note.quote}
        </blockquote>
      )}
      <NoteEditor note={note} onChanged={onChanged} onDeleted={onDeleted} />
    </div>
  );
}
