"use client";

import { Plus, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { NewNoteForm, NoteEditor } from "@/components/note-editor";
import { Button } from "@/components/ui";
import type { Note } from "@/lib/api";
import type { Place } from "@/lib/article";
import { NOTE_LABELS } from "@/lib/notes";

type NotesPanelProps = {
  paperId: string;
  notes: Note[];
  places: Map<string, Place | null>;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onGoTo: (position: number) => void;
  onCreated: (note: Note) => void;
  onChanged: (note: Note) => void;
  onDeleted: (note: Note) => void;
  onClose: () => void;
};

export function NotesPanel(props: NotesPanelProps) {
  const { paperId, notes, places, selectedId, onSelect, onGoTo, onCreated, onClose } = props;
  const [writing, setWriting] = useState(false);
  const selectedCard = useRef<HTMLLIElement>(null);

  useEffect(() => {
    if (selectedId) selectedCard.current?.scrollIntoView({ block: "nearest" });
  }, [selectedId]);

  // In the order of the article. Notes about the whole paper come first.
  const placeOf = (note: Note) => places.get(note.id)?.position ?? -1;
  const startOf = (note: Note) => places.get(note.id)?.start ?? 0;
  const sorted = notes.toSorted((a, b) => placeOf(a) - placeOf(b) || startOf(a) - startOf(b));

  return (
    <>
      <button
        type="button"
        aria-label="Close notes"
        onClick={onClose}
        className="fixed inset-0 z-20 bg-shade/50 xl:hidden"
      />
      <aside
        aria-label="Notes"
        className="fixed inset-y-0 right-0 z-30 flex h-screen w-80 max-w-[90vw] shrink-0 flex-col border-l border-line bg-surface xl:sticky xl:top-0 xl:z-auto"
      >
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-line px-4">
          <h2 className="text-title">Notes</h2>
          <span className="flex items-center">
            <Button look="quiet" className="!px-2" onClick={() => setWriting(true)}>
              <Plus aria-hidden="true" className="size-4" strokeWidth={1.75} />
              New
            </Button>
            <Button look="quiet" className="!px-2" aria-label="Close notes" onClick={onClose}>
              <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          </span>
        </header>
        <div className="flex-1 overflow-y-auto bg-background p-4">
          {writing && (
            <div className="mb-4 rounded-xl border border-line bg-surface p-3">
              <NewNoteForm
                paperId={paperId}
                onCancel={() => setWriting(false)}
                onCreated={(note) => {
                  setWriting(false);
                  onCreated(note);
                }}
              />
            </div>
          )}
          {sorted.length === 0 && !writing && (
            <p className="py-8 text-center text-secondary">
              Select text in the article to highlight it or add a note.
            </p>
          )}
          <ul className="flex flex-col gap-3">
            {sorted.map((note) => {
              const place = places.get(note.id);
              const selected = note.id === selectedId;
              return (
                <li
                  key={note.id}
                  ref={selected ? selectedCard : undefined}
                  className={`rounded-lg border bg-surface p-3 ${selected ? "border-accent" : "border-line"}`}
                >
                  <button
                    type="button"
                    aria-expanded={selected}
                    onClick={() => onSelect(selected ? null : note.id)}
                    className="block w-full text-left"
                  >
                    <span className="flex justify-between gap-2 text-label text-secondary">
                      {NOTE_LABELS[note.kind]}
                      {note.page !== null && <span>Page {note.page}</span>}
                    </span>
                    {note.quote && (
                      <span
                        className={`mt-1.5 block break-words border-l-2 border-line-strong pl-2 font-serif ${selected ? "" : "line-clamp-3"}`}
                      >
                        {note.quote}
                      </span>
                    )}
                    {note.body && !selected && (
                      <span className="mt-2 line-clamp-4 whitespace-pre-wrap break-words">{note.body}</span>
                    )}
                  </button>
                  {selected && (
                    <div className="mt-3 flex flex-col gap-3">
                      {place && (
                        <button
                          type="button"
                          onClick={() => onGoTo(place.position)}
                          className="self-start text-small text-secondary underline hover:text-ink"
                        >
                          Go to passage
                        </button>
                      )}
                      <NoteEditor
                        key={note.id}
                        note={note}
                        onChanged={props.onChanged}
                        onDeleted={props.onDeleted}
                        autoFocus={note.kind === "highlight" && !note.body}
                      />
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      </aside>
    </>
  );
}
