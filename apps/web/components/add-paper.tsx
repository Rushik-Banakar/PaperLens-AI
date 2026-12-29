"use client";

import { FileText, FileUp, Link2, Upload, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { type DragEvent, type FormEvent, useRef, useState } from "react";
import { importPaper, uploadPaper } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import { findFileProblem, formatSize } from "@/lib/papers";
import { Modal } from "./modal";
import { useSession } from "./session";
import { Button, ErrorNote, Field } from "./ui";

export function AddPaperButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)}>
        <FileUp aria-hidden="true" className="size-4" strokeWidth={1.75} />
        {DEMO ? "Add Paper" : "Upload Paper"}
      </Button>
      {open && <AddPaperDialog onClose={() => setOpen(false)} />}
    </>
  );
}

const SOURCES = [
  { value: "file", label: "Upload PDF", icon: FileUp },
  { value: "arxiv", label: "Import from arXiv", icon: Link2 },
] as const;

function AddPaperDialog({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const { explainError } = useSession();
  const [source, setSource] = useState<"file" | "arxiv">(DEMO ? "arxiv" : "file");
  const [file, setFile] = useState<File | null>(null);
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  function choose(chosen: File | undefined) {
    if (!chosen) return;
    const fileProblem = findFileProblem(chosen);
    setFile(fileProblem ? null : chosen);
    setProblem(fileProblem);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (source === "file" && !file) return;
    setBusy(true);
    setProblem("");
    try {
      const { paper } = await (source === "file" && file ? uploadPaper(file) : importPaper(link));
      router.push(`/library/${paper.id}`); // Also right for a paper that was already there.
      onClose();
    } catch (error) {
      setProblem(explainError(error));
      setBusy(false);
    }
  }

  const ready = source === "file" ? file !== null : link.trim() !== "";
  return (
    <Modal title="Add a research paper" busy={busy} onClose={onClose}>
      <form onSubmit={submit}>
        <div className="flex flex-col gap-4 p-6">
          {!DEMO && (
            <div
              role="group"
              aria-label="Where the paper comes from"
              className="flex gap-1 rounded-md border border-line bg-background p-1"
            >
              {SOURCES.map(({ value, label, icon: Icon }) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={source === value}
                  disabled={busy}
                  onClick={() => {
                    setSource(value);
                    setProblem("");
                  }}
                  className={`flex flex-1 items-center justify-center gap-2 rounded border px-3 py-2 text-label ${
                    source === value
                      ? "border-line bg-surface"
                      : "border-transparent text-secondary hover:text-ink"
                  }`}
                >
                  <Icon aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  {label}
                </button>
              ))}
            </div>
          )}

          {source === "arxiv" ? (
            <Field
              id="arxiv"
              label="arXiv link or ID"
              placeholder="https://arxiv.org/abs/1706.03762"
              hint={
                DEMO
                  ? "PaperLens AI reads arXiv's web version. Most papers of recent years have one."
                  : "Papers with up to 50 pages. PaperLens AI downloads the PDF for you."
              }
              value={link}
              onChange={(event) => setLink(event.target.value)}
              readOnly={busy}
              maxLength={200}
              autoFocus
            />
          ) : file ? (
            <div className="flex items-center gap-3 rounded-lg border border-line p-3">
              <FileText aria-hidden="true" className="size-5 shrink-0 text-accent" strokeWidth={1.75} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-label">{file.name}</span>
                <span className="font-mono text-xs text-secondary">{formatSize(file.size)}</span>
              </span>
              <button
                type="button"
                aria-label="Remove this file"
                disabled={busy}
                onClick={() => setFile(null)}
                className="rounded-md p-2 text-secondary hover:text-ink"
              >
                <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
              </button>
            </div>
          ) : (
            <DropArea onChoose={choose} />
          )}
          <ErrorNote>{problem}</ErrorNote>
        </div>

        <footer className="flex justify-end gap-3 border-t border-line bg-background px-6 py-4">
          <Button look="secondary" disabled={busy} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={busy} disabled={!ready}>
            {source === "file"
              ? "Upload and Process"
              : busy
                ? "Getting it from arXiv"
                : "Add to Library"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}

function DropArea({ onChoose }: { onChoose: (file: File | undefined) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  function drop(event: DragEvent) {
    event.preventDefault(); // Otherwise the browser opens the file.
    setOver(false);
    onChoose(event.dataTransfer.files[0]);
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`flex flex-col items-center gap-3 rounded-lg border border-dashed p-6 text-center ${
        over ? "border-accent bg-highlight" : "border-line-strong bg-background"
      }`}
    >
      <Upload aria-hidden="true" className="size-5 text-accent" strokeWidth={1.75} />
      <p className="text-sm font-medium">Drop your PDF here</p>
      <p className="text-small text-secondary">Supported format: PDF · Max 25 MB · Max 50 pages</p>
      <Button look="secondary" onClick={() => input.current?.click()}>
        Browse Files
      </Button>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        aria-label="PDF file"
        hidden
        onChange={(event) => onChoose(event.target.files?.[0])}
      />
    </div>
  );
}
