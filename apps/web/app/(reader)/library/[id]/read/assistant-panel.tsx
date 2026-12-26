"use client";

import {
  Bookmark,
  BookmarkCheck,
  Check,
  Copy,
  ExternalLink,
  LoaderCircle,
  Maximize2,
  Minimize2,
  Plus,
  RotateCw,
  Send,
  Square,
  Trash2,
  X,
} from "lucide-react";
import Link from "next/link";
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { Modal } from "@/components/modal";
import { Button, buttonClass, ErrorNote, INPUT } from "@/components/ui";
import type { ChatMode, ChatStage, SelectedPassage, Source, Turn } from "@/lib/api";
import { describePlace, type Inline, parseAnswer, plainText, turnAsNote } from "@/lib/chat";
import type { Chat } from "./use-chat";

const STAGES: Record<ChatStage, string> = {
  searching: "Searching the paper...",
  rephrasing: "Searching again with other words...",
  looking_outside: "Looking in your library and on arXiv...",
  writing: "Writing the answer...",
};

const FIRST_QUESTIONS = [
  "What problem does this paper solve?",
  "How does the proposed method work?",
  "What are the main results?",
];

type AssistantPanelProps = {
  chat: Chat;
  /** Text that the user selected to ask about. */
  passage: SelectedPassage | null;
  expanded: boolean;
  onPassage: (passage: SelectedPassage | null) => void;
  onExpand: (expanded: boolean) => void;
  onGoTo: (source: Source) => void;
  onSave: (text: string) => Promise<boolean>;
  onClose: () => void;
};

export function AssistantPanel(props: AssistantPanelProps) {
  const { chat, passage, expanded, onPassage, onExpand, onGoTo, onSave, onClose } = props;
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<ChatMode>("paper");
  const [deleting, setDeleting] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const isBusy = chat.stage !== null;
  const last = chat.turns.at(-1);
  const current = chat.conversations.find(({ id }) => id === chat.currentId);

  useEffect(() => {
    if (passage) input.current?.focus();
  }, [passage]);

  // Follow the answer while it grows, unless the user scrolled up to read something.
  const isAtEnd = useRef(true);
  useEffect(() => {
    if (isAtEnd.current && list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [chat.turns, chat.stage]);

  async function send(text: string) {
    const words = text.trim();
    if (!words || isBusy) return;
    isAtEnd.current = true;
    setQuestion("");
    const asked = passage;
    onPassage(null);
    if (!(await chat.ask(words, mode, asked))) {
      setQuestion((now) => now || words);
      if (asked) onPassage(asked);
    }
  }

  function onKeyDown(event: KeyboardEvent) {
    // "isComposing": Enter also confirms a word in Japanese and other keyboards.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    void send(question);
  }

  return (
    <>
      <button
        type="button"
        aria-label="Close assistant"
        onClick={onClose}
        className="fixed inset-0 z-20 bg-ink/40 xl:hidden"
      />
      <aside
        aria-label="Research Assistant"
        className={`fixed inset-y-0 right-0 z-30 flex h-dvh w-96 max-w-[94vw] shrink-0 flex-col border-l border-line bg-surface xl:sticky xl:top-0 xl:z-auto ${expanded ? "xl:w-[560px]" : "xl:w-[340px]"}`}
      >
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-line px-4">
          <h2 className="whitespace-nowrap text-title">Research Assistant</h2>
          <span className="flex items-center">
            <Button look="quiet" className="!px-2" onClick={chat.startNew}>
              <Plus aria-hidden="true" className="size-4" strokeWidth={1.75} />
              New
            </Button>
            <Button
              look="quiet"
              className="!px-2 max-xl:hidden"
              aria-label={expanded ? "Make smaller" : "Make larger"}
              onClick={() => onExpand(!expanded)}
            >
              {expanded ? (
                <Minimize2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
              ) : (
                <Maximize2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
              )}
            </Button>
            <Button look="quiet" className="!px-2" aria-label="Close assistant" onClick={onClose}>
              <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          </span>
        </header>

        <div className="flex shrink-0 flex-col gap-3 border-b border-line bg-background p-4">
          {chat.conversations.length > 0 && (
            <div className="flex gap-2">
              <select
                aria-label="Conversation"
                value={chat.currentId ?? ""}
                onChange={({ target }) => (target.value ? chat.open(target.value) : chat.startNew())}
                className={`${INPUT} min-w-0 flex-1 truncate`}
              >
                <option value="">New conversation</option>
                {chat.conversations.map(({ id, title }) => (
                  <option key={id} value={id}>
                    {title}
                  </option>
                ))}
              </select>
              {current && (
                <Button
                  look="quiet"
                  className="!px-2"
                  aria-label="Delete conversation"
                  onClick={() => setDeleting(true)}
                >
                  <Trash2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
                </Button>
              )}
            </div>
          )}
          <div
            role="group"
            aria-label="Where to look for answers"
            className="grid grid-cols-2 gap-1 rounded-md border border-line bg-surface p-1"
          >
            {(["paper", "sources"] as const).map((choice) => (
              <button
                key={choice}
                type="button"
                aria-pressed={mode === choice}
                onClick={() => setMode(choice)}
                className={`rounded border px-2 py-1 text-label ${
                  mode === choice
                    ? "border-line bg-background text-ink"
                    : "border-transparent text-secondary hover:text-ink"
                }`}
              >
                {choice === "paper" ? "Paper Only" : "Paper + Sources"}
              </button>
            ))}
          </div>
          {mode === "sources" && (
            <p className="text-label text-secondary">
              Also searches your other papers and abstracts on arXiv. Only technical terms are sent to
              arXiv.
            </p>
          )}
        </div>

        <div
          ref={list}
          onScroll={({ currentTarget: { scrollHeight, scrollTop, clientHeight } }) => {
            isAtEnd.current = scrollHeight - scrollTop - clientHeight < 60;
          }}
          className="flex flex-1 flex-col gap-4 overflow-y-auto p-4"
        >
          {chat.turns.length === 0 && !isBusy && !chat.currentId && (
            <>
              <p className="text-secondary">
                Ask anything about this paper. Every answer names the passages it comes from.
              </p>
              <Suggestions title="For example" questions={FIRST_QUESTIONS} onChoose={send} />
            </>
          )}
          {chat.turns.map((turn) => (
            <TurnView
              key={turn.id}
              turn={turn}
              stage={turn === last ? chat.stage : null}
              onGoTo={onGoTo}
              onSave={onSave}
              onAgain={
                turn === last && !isBusy
                  ? () => void chat.ask(turn.question, turn.mode, turn.passage, turn)
                  : undefined
              }
            />
          ))}
          {isBusy && last?.status !== "writing" && <Working stage={chat.stage} />}
          {!isBusy && last && last.follow_ups.length > 0 && (
            <Suggestions title="Suggested follow-ups" questions={last.follow_ups.map(plainText)} onChoose={send} />
          )}
          {chat.problem && (
            <div className="flex flex-col gap-3">
              <ErrorNote>{chat.problem.message}</ErrorNote>
              {chat.problem.code === "CONSENT_REQUIRED" && (
                <Link href="/settings" className={buttonClass("secondary", "self-start")}>
                  Open Settings
                </Link>
              )}
            </div>
          )}
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            void send(question);
          }}
          className="flex shrink-0 flex-col gap-2 border-t border-line p-4"
        >
          {passage && (
            <div className="flex items-start gap-2 rounded-md border border-line bg-background p-2">
              <p className="line-clamp-2 flex-1 text-small text-secondary">
                <span className="text-label text-ink">Selected text: </span>“{passage.quote}”
              </p>
              <button type="button" aria-label="Remove selected text" onClick={() => onPassage(null)}>
                <X aria-hidden="true" className="size-4 text-secondary" strokeWidth={1.75} />
              </button>
            </div>
          )}
          <textarea
            ref={input}
            aria-label="Your question"
            placeholder={passage ? "Ask about the selected text" : "Ask a question about this paper"}
            rows={expanded ? 3 : 2}
            maxLength={1000}
            value={question}
            onChange={({ target }) => setQuestion(target.value)}
            onKeyDown={onKeyDown}
            className={`${INPUT} resize-none`}
          />
          <div className="flex items-center justify-between gap-2">
            <p className="text-label text-secondary">AI can be wrong. Check the sources.</p>
            {isBusy ? (
              <Button look="secondary" onClick={chat.stop}>
                <Square aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
                Stop
              </Button>
            ) : (
              <Button type="submit" disabled={!question.trim()}>
                <Send aria-hidden="true" className="size-4" strokeWidth={1.75} />
                Send
              </Button>
            )}
          </div>
        </form>
      </aside>

      {deleting && current && (
        <Modal title="Delete this conversation?" busy={false} onClose={() => setDeleting(false)}>
          <p className="break-words px-6 py-4 text-secondary">
            “{current.title}” and its answers will be deleted. Answers that you saved to My Notes stay.
          </p>
          <div className="flex justify-end gap-3 border-t border-line px-6 py-4">
            <Button look="secondary" onClick={() => setDeleting(false)}>
              Cancel
            </Button>
            <Button
              look="danger"
              onClick={() => {
                setDeleting(false);
                void chat.remove(current.id);
              }}
            >
              Delete
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}

type TurnViewProps = {
  turn: Turn;
  stage: ChatStage | null;
  onGoTo: (source: Source) => void;
  onSave: (text: string) => Promise<boolean>;
  onAgain?: () => void;
};

function TurnView({ turn, stage, onGoTo, onSave, onAgain }: TurnViewProps) {
  const isWriting = turn.status === "writing" && stage !== null;
  const inPaper = turn.sources.filter(({ kind }) => kind === "paper");
  const elsewhere = turn.sources.filter(({ kind }) => kind !== "paper");
  return (
    <>
      <div className="rounded-lg border border-line bg-background p-3">
        <p className="text-label text-secondary">You</p>
        {turn.passage && (
          <p className="mt-1 line-clamp-2 border-l-2 border-line-strong pl-2 text-small text-secondary">
            {turn.passage.quote}
          </p>
        )}
        <p className="mt-1 whitespace-pre-wrap break-words">{turn.question}</p>
      </div>
      <div className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-3">
        <p className="flex justify-between gap-2 text-label">
          PaperLens Assistant
          <span className="text-secondary">{turn.mode === "paper" ? "Paper Only" : "Paper + Sources"}</span>
        </p>
        {turn.status === "not_found" && (
          <p className="rounded-md bg-highlight px-3 py-2 text-label">Not answered in this paper</p>
        )}
        {turn.answer && (
          <div className="flex flex-col gap-2">
            <Answer text={turn.answer} sources={turn.sources} onGoTo={onGoTo} />
          </div>
        )}
        {isWriting && <Working stage={stage} />}
        {turn.status === "failed" && <ErrorNote>{turn.problem}</ErrorNote>}
        {turn.status === "stopped" && (
          <p className="text-small text-secondary">
            This answer was stopped, so it is incomplete and its sources were not checked.
          </p>
        )}
        {turn.status === "complete" && turn.problem && (
          <p className="text-small text-secondary">{turn.problem}</p>
        )}
        {turn.status === "complete" && turn.sources.length === 0 && (
          <p className="text-small text-secondary">
            This answer names no passage of the paper, so please check it yourself.
          </p>
        )}
        {inPaper.length > 0 && (
          <SourceRow title="Evidence:">
            {inPaper.map((source) => (
              <button
                key={source.number}
                type="button"
                title={source.quote}
                onClick={() => onGoTo(source)}
                className={SOURCE_LOOK}
              >
                {source.number} · {describePlace(source)}
              </button>
            ))}
          </SourceRow>
        )}
        {elsewhere.length > 0 && (
          <SourceRow title="From other papers:">
            {elsewhere.map((source) => (
              <OtherPaper key={source.number} source={source} />
            ))}
          </SourceRow>
        )}
        {!isWriting && turn.status !== "writing" && (
          <Actions turn={turn} onSave={onSave} onAgain={onAgain} />
        )}
      </div>
    </>
  );
}

const SOURCE_LOOK =
  "max-w-full break-words rounded bg-highlight px-2 py-1 text-left font-mono text-label hover:bg-line";

function SourceRow({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
      <span className="text-label text-secondary">{title}</span>
      {children}
    </div>
  );
}

function OtherPaper({ source }: { source: Source }) {
  if (source.kind === "library") {
    return (
      <Link
        href={`/library/${source.paper_id}/read#block-${source.position}`}
        title={source.quote}
        className={SOURCE_LOOK}
      >
        {source.number} · Library: {source.title}, {describePlace(source)}
      </Link>
    );
  }
  return (
    <a
      href={`https://arxiv.org/abs/${source.arxiv_id}`}
      target="_blank"
      rel="noreferrer"
      title={source.quote}
      className={SOURCE_LOOK}
    >
      {source.number} · arXiv: {source.title}{" "}
      <ExternalLink aria-label="opens in a new tab" className="inline size-3" strokeWidth={1.75} />
    </a>
  );
}

type AnswerProps = { text: string; sources: Source[]; onGoTo: (source: Source) => void };

function Answer({ text, sources, onGoTo }: AnswerProps) {
  function show(part: Inline, index: number) {
    if (part.kind === "text") return part.text;
    if (part.kind === "bold") return <strong key={index}>{part.text}</strong>;
    if (part.kind === "code") {
      return (
        <code key={index} className="font-mono text-small">
          {part.text}
        </code>
      );
    }
    const source = sources.find(({ number }) => number === part.number);
    const look = "mx-0.5 rounded bg-highlight px-1 align-super text-[10px] font-medium leading-none";
    // Sources only become links after the server has checked them.
    if (source?.kind !== "paper") {
      return (
        <span key={index} className={look}>
          {part.number}
        </span>
      );
    }
    return (
      <button
        key={index}
        type="button"
        aria-label={`Source ${part.number}: ${describePlace(source)}`}
        title={source.quote}
        onClick={() => onGoTo(source)}
        className={`${look} hover:bg-line`}
      >
        {part.number}
      </button>
    );
  }
  return parseAnswer(text).map(({ kind, lines }, index) =>
    kind === "list" ? (
      <ul key={index} className="flex list-disc flex-col gap-1 pl-5">
        {lines.map((line, row) => (
          <li key={row} className="break-words">
            {line.map(show)}
          </li>
        ))}
      </ul>
    ) : (
      <p key={index} className="break-words">
        {lines.flatMap((line, row) => [row > 0 ? " " : "", ...line.map(show)])}
      </p>
    ),
  );
}

function Working({ stage }: { stage: ChatStage | null }) {
  if (!stage) return null;
  return (
    <p role="status" className="flex items-center gap-2 text-small text-secondary">
      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" strokeWidth={1.75} />
      {STAGES[stage]}
    </p>
  );
}

type ActionsProps = Pick<TurnViewProps, "turn" | "onSave" | "onAgain">;

function Actions({ turn, onSave, onAgain }: ActionsProps) {
  const [copied, setCopied] = useState(false);
  const [saved, setSaved] = useState(false);
  const button = "flex items-center gap-1.5 text-label text-secondary hover:text-ink";
  const isUseful = turn.answer !== "" && turn.status !== "failed";
  if (!isUseful && !onAgain) return null;
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-2 border-t border-line pt-3">
      {isUseful && (
        <>
          <button
            type="button"
            className={button}
            onClick={async () => {
              // Browsers can refuse this. Then the button simply does not change.
              await navigator.clipboard.writeText(turnAsNote(turn)).then(
                () => setCopied(true),
                () => {},
              );
            }}
          >
            {copied ? (
              <Check aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            ) : (
              <Copy aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            )}
            {copied ? "Copied" : "Copy"}
          </button>
          <button
            type="button"
            className={button}
            disabled={saved}
            onClick={async () => setSaved(await onSave(turnAsNote(turn)))}
          >
            {saved ? (
              <BookmarkCheck aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            ) : (
              <Bookmark aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
            )}
            {saved ? "Saved to My Notes" : "Save to notes"}
          </button>
        </>
      )}
      {onAgain && (
        <button type="button" className={button} onClick={onAgain}>
          <RotateCw aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
          {isUseful ? "Answer again" : "Try again"}
        </button>
      )}
    </div>
  );
}

type SuggestionsProps = {
  title: string;
  questions: string[];
  onChoose: (question: string) => void;
};

function Suggestions({ title, questions, onChoose }: SuggestionsProps) {
  return (
    <div className="flex flex-col gap-2">
      <p className="text-label text-secondary">{title}</p>
      {questions.map((question) => (
        <button
          key={question}
          type="button"
          onClick={() => onChoose(question)}
          className="rounded-lg border border-line bg-background p-3 text-left text-small hover:border-line-strong"
        >
          {question}
        </button>
      ))}
    </div>
  );
}
