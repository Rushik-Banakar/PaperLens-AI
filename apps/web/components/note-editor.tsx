"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { createNote, deleteNote, type Note, updateNote } from "@/lib/api";
import { useSession } from "./session";
import { Button, ErrorNote, INPUT } from "./ui";

const TEXT_AREA = `${INPUT} min-h-28 resize-y`;
const MAX_LENGTH = 20_000;

type NoteEditorProps = {
  note: Note;
  onChanged: (note: Note) => void;
  onDeleted: (note: Note) => void;
  autoFocus?: boolean;
};

/** Edits the user's words in a note. Render it with key={note.id}. */
export function NoteEditor({ note, onChanged, onDeleted, autoFocus }: NoteEditorProps) {
  const { explainError } = useSession();
  const [body, setBody] = useState(note.body);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const running = useRef(false); // Leaving the text field and "Save" can happen together.
  const changed = body.trim() !== note.body;

  // Keep typed words when the editor disappears, for example after pressing Escape.
  const saveUnsaved = useRef(() => {});
  useEffect(() => {
    saveUnsaved.current = () => {
      if (changed && !running.current) updateNote(note, body.trim()).then(onChanged, () => {});
    };
  });
  useEffect(() => () => saveUnsaved.current(), []);

  async function run(action: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      running.current = false;
      setBusy(false);
    }
  }

  function save() {
    if (changed) void run(async () => onChanged(await updateNote(note, body.trim())));
  }

  function remove() {
    // Highlights are quick to make again. Written words are not.
    if (note.body && !confirming) return setConfirming(true);
    void run(async () => {
      await deleteNote(note.id);
      saveUnsaved.current = () => {};
      onDeleted(note);
    });
  }

  return (
    <div className="flex flex-col gap-3">
      <textarea
        aria-label="Your note"
        placeholder="Write your thoughts..."
        value={body}
        onChange={(event) => setBody(event.target.value)}
        onBlur={save}
        maxLength={MAX_LENGTH}
        autoFocus={autoFocus}
        className={TEXT_AREA}
      />
      <ErrorNote>{problem}</ErrorNote>
      <div className="flex items-center gap-2">
        <Button busy={busy} disabled={!changed} onClick={save}>
          Save
        </Button>
        <Button
          look={confirming ? "danger" : "quiet"}
          disabled={busy}
          onClick={remove}
          onBlur={() => setConfirming(false)}
        >
          {confirming ? "Delete for good?" : "Delete"}
        </Button>
        {!changed && note.revision > 1 && (
          <span role="status" className="ml-auto text-small text-secondary">
            Saved
          </span>
        )}
      </div>
    </div>
  );
}

type NewNoteFormProps = {
  paperId?: string;
  onCreated: (note: Note) => void;
  onCancel: () => void;
};

export function NewNoteForm({ paperId, onCreated, onCancel }: NewNoteFormProps) {
  const { explainError } = useSession();
  const [body, setBody] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem("");
    try {
      onCreated(await createNote({ kind: "note", body: body.trim(), paper_id: paperId ?? null }));
    } catch (error) {
      setProblem(explainError(error));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <textarea
        aria-label="New note"
        placeholder="Write your thoughts..."
        value={body}
        onChange={(event) => setBody(event.target.value)}
        maxLength={MAX_LENGTH}
        autoFocus
        className={TEXT_AREA}
      />
      <ErrorNote>{problem}</ErrorNote>
      <div className="flex gap-2">
        <Button type="submit" busy={busy} disabled={!body.trim()}>
          Save note
        </Button>
        <Button look="quiet" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
