"use client";

import Link from "next/link";
import { type FormEvent, useState } from "react";
import { Modal } from "@/components/modal";
import { useSession } from "@/components/session";
import { StatusLabel } from "@/components/status-label";
import { MemorySwitch } from "@/components/switch";
import { Button, ErrorNote, INPUT } from "@/components/ui";
import {
  addMemoryNote,
  changeMemoryNote,
  deleteMemoryNote,
  getMemory,
  type Memory,
  type MemoryNote,
  resetMemory,
  setConceptStatus,
  updateProfile,
} from "@/lib/api";
import { capitalize } from "@/lib/graph";
import { conceptLink, MAX_NOTE_LENGTH, MAX_NOTES, showDate } from "@/lib/memory";
import { usePolled } from "@/lib/use-polled";

const FEW = 6;
const never = () => false;

type Run = (action: () => Promise<unknown>) => Promise<boolean>;

/** Changes here are saved at once, unlike the form above. */
export function MemorySettings() {
  const { profile, setProfile, explainError } = useSession();
  const { value: memory, problem: loadProblem, reload } = usePolled(getMemory, never);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [isResetting, setIsResetting] = useState(false);

  /** Resolves to true if it worked. */
  const run: Run = async (action) => {
    setBusy(true);
    setProblem("");
    try {
      await action();
      reload();
      return true;
    } catch (error) {
      setProblem(explainError(error));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const isOn = profile.memory_enabled;
  const isEmpty = !memory || (memory.notes.length === 0 && memory.concepts.length === 0);
  return (
    <>
      <MemorySwitch
        checked={isOn}
        disabled={busy}
        onChange={(memory_enabled) =>
          run(async () => setProfile(await updateProfile(profile.revision, { memory_enabled })))
        }
      />
      <ErrorNote>{problem || loadProblem}</ErrorNote>
      {!isOn && !isEmpty && (
        <p className="rounded-md border border-line bg-background p-3 text-small">
          The memory is off. What is saved below is not used, and nothing new is added.
        </p>
      )}
      {memory && (isOn || memory.notes.length > 0) && (
        <Notes notes={memory.notes} isOn={isOn} busy={busy} run={run} />
      )}
      {memory && (isOn || memory.concepts.length > 0) && (
        <Concepts concepts={memory.concepts} busy={busy} run={run} />
      )}
      {!isEmpty && (
        <div className="border-t border-line pt-4">
          <Button look="secondary" disabled={busy} onClick={() => setIsResetting(true)}>
            Reset Learning Memory
          </Button>
        </div>
      )}
      {isResetting && (
        <Modal
          title="Reset your learning memory?"
          busy={busy}
          onClose={() => setIsResetting(false)}
        >
          <div className="flex flex-col gap-4 p-6">
            <p className="text-secondary">
              This deletes your notes about yourself, all marked concepts, and the explanations that
              were written with your notes. Your papers, study notes and chats stay. It cannot be
              undone.
            </p>
            <div className="flex justify-end gap-3">
              <Button look="secondary" disabled={busy} onClick={() => setIsResetting(false)}>
                Cancel
              </Button>
              <Button
                look="danger"
                busy={busy}
                onClick={async () => {
                  await run(resetMemory);
                  setIsResetting(false);
                }}
              >
                Reset Memory
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}

type NotesProps = { notes: MemoryNote[]; isOn: boolean; busy: boolean; run: Run };

function Notes({ notes, isOn, busy, run }: NotesProps) {
  const [text, setText] = useState("");
  const [editing, setEditing] = useState<MemoryNote | null>(null);

  async function add(event: FormEvent) {
    event.preventDefault();
    if (await run(() => addMemoryNote(text))) setText("");
  }

  async function saveEdited(event: FormEvent) {
    event.preventDefault();
    if (editing && (await run(() => changeMemoryNote(editing.id, editing.text)))) setEditing(null);
  }

  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-label">How should things be explained to you?</h3>
      <p className="text-small text-secondary">
        For example: “Use PyTorch examples” or “I find probability hard”. The AI gets these notes
        when it explains a term. After a change, it writes new explanations for the terms you open.
      </p>
      {notes.length > 0 && (
        <ul className="divide-y divide-line rounded-md border border-line">
          {notes.map((note) =>
            editing?.id === note.id ? (
              <li key={note.id} className="p-2">
                <form onSubmit={saveEdited} className="flex flex-wrap gap-2">
                  <input
                    autoFocus
                    aria-label="Change the note"
                    value={editing.text}
                    onChange={(event) => setEditing({ ...editing, text: event.target.value })}
                    maxLength={MAX_NOTE_LENGTH}
                    className={`${INPUT} min-w-0 flex-1 basis-56`}
                  />
                  <Button type="submit" disabled={busy || !editing.text.trim()}>
                    Save
                  </Button>
                  <Button look="secondary" disabled={busy} onClick={() => setEditing(null)}>
                    Cancel
                  </Button>
                </form>
              </li>
            ) : (
              <li key={note.id} className="flex items-center justify-between gap-4 px-3 py-2">
                <span className="min-w-0 break-words text-small">{note.text}</span>
                <span className="flex shrink-0 gap-3 text-label">
                  {isOn && (
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={`Edit: ${note.text}`}
                      onClick={() => setEditing(note)}
                      className="hover:underline"
                    >
                      Edit
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busy}
                    aria-label={`Remove: ${note.text}`}
                    onClick={() => run(() => deleteMemoryNote(note.id))}
                    className="text-error hover:underline"
                  >
                    Remove
                  </button>
                </span>
              </li>
            ),
          )}
        </ul>
      )}
      {isOn && notes.length < MAX_NOTES && (
        <form onSubmit={add} className="flex gap-2">
          <input
            aria-label="New note"
            placeholder="Add a note"
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={MAX_NOTE_LENGTH}
            className={INPUT}
          />
          <Button type="submit" look="secondary" disabled={busy || !text.trim()}>
            Add
          </Button>
        </form>
      )}
    </div>
  );
}

type ConceptsProps = { concepts: Memory["concepts"]; busy: boolean; run: Run };

function Concepts({ concepts, busy, run }: ConceptsProps) {
  const [showAll, setShowAll] = useState(false);
  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-label">Concepts you marked</h3>
      <p className="text-small text-secondary">
        Understood concepts are explained one level deeper, and learning paths skip them. After 30
        days, PaperLens asks if you still know them.
      </p>
      {concepts.length === 0 ? (
        <p className="rounded-md border border-line bg-background p-3 text-small">
          Nothing yet. Mark a concept in the Knowledge Graph, or in an explanation while you read.
        </p>
      ) : (
        <ul className="divide-y divide-line rounded-md border border-line">
          {concepts.slice(0, showAll ? undefined : FEW).map((concept) => (
            <li
              key={concept.key}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-3 py-2"
            >
              <Link
                href={conceptLink(concept.key)}
                className="min-w-0 break-words text-small font-medium hover:underline"
              >
                {capitalize(concept.name)}
              </Link>
              <span className="flex items-center gap-3">
                <StatusLabel status={concept.status} needsReview={concept.needs_review} />
                <span className="text-small text-secondary">{showDate(concept.changed_at)}</span>
                <button
                  type="button"
                  disabled={busy}
                  aria-label={`Remove: ${concept.name}`}
                  onClick={() => run(() => setConceptStatus(concept.key, "unknown"))}
                  className="text-label text-error hover:underline"
                >
                  Remove
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
      {concepts.length > FEW && (
        <Button look="quiet" className="self-start" onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer" : `Show all ${concepts.length}`}
        </Button>
      )}
    </div>
  );
}
