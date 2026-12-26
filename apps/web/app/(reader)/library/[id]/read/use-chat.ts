"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "@/components/session";
import {
  ApiError,
  askQuestion,
  type ChatMode,
  type ChatStage,
  type Conversation,
  deleteConversation,
  getConversation,
  listConversations,
  type SelectedPassage,
  type Turn,
} from "@/lib/api";

export type Problem = { code: string; message: string };
export type Chat = ReturnType<typeof useChat>;

const wait = (milliseconds: number) => new Promise((done) => setTimeout(done, milliseconds));

/** The conversations about one paper. Keeps working while the assistant panel is closed. */
export function useChat(paperId: string) {
  const { explainError } = useSession();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentId, setCurrentId] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [stage, setStage] = useState<ChatStage | null>(null); // Empty when nothing is being written.
  const [problem, setProblem] = useState<Problem | null>(null);
  const running = useRef<AbortController | null>(null);
  const opened = useRef(0); // So that a slow answer never opens an old conversation again.

  const report = useCallback(
    (error: unknown) =>
      setProblem({
        code: error instanceof ApiError ? error.code : "",
        message: explainError(error),
      }),
    [explainError],
  );

  const open = useCallback(
    async (id: string) => {
      const request = ++opened.current;
      running.current?.abort();
      setCurrentId(id);
      setTurns([]);
      setProblem(null);
      try {
        const conversation = await getConversation(id);
        if (request === opened.current) setTurns(conversation.turns);
      } catch (error) {
        if (request === opened.current) report(error);
      }
    },
    [report],
  );

  useEffect(() => {
    let active = true;
    listConversations(paperId)
      .then(({ items }) => {
        if (!active) return;
        setConversations(items);
        if (items[0] && opened.current === 0) void open(items[0].id);
      })
      .catch((error) => active && report(error));
    return () => {
      active = false;
      running.current?.abort();
    };
  }, [paperId, open, report]);

  function startNew() {
    opened.current++;
    running.current?.abort();
    setCurrentId(null);
    setTurns([]);
    setProblem(null);
  }

  async function remove(id: string) {
    try {
      await deleteConversation(id);
      setConversations((all) => all.filter((item) => item.id !== id));
      if (id === currentId) startNew();
    } catch (error) {
      report(error);
    }
  }

  /** Returns false if the question was not accepted, so the user can send it again. */
  async function ask(
    question: string,
    mode: ChatMode,
    passage: SelectedPassage | null,
    again?: Turn,
  ): Promise<boolean> {
    if (running.current) return false;
    const controller = new AbortController();
    running.current = controller;
    const request = ++opened.current;
    const isCurrent = () => request === opened.current;
    const id = again?.id ?? crypto.randomUUID();
    let accepted = false;
    let finished = false;
    const change = (update: (turn: Turn) => Turn) =>
      isCurrent() && setTurns((all) => all.map((turn) => (turn.id === id ? update(turn) : turn)));

    setProblem(null);
    setStage("searching");
    try {
      for (let attempt = 1; ; attempt++) {
        try {
          await askQuestion(
            paperId,
            { id, conversation_id: currentId, question, mode, passage },
            (event) => {
              if (event.type === "accepted") {
                accepted = true;
                const { turn } = event;
                if (isCurrent()) {
                  setCurrentId(turn.conversation_id);
                  setTurns((all) => [...all.filter((old) => old.id !== turn.id), turn]);
                }
                setConversations((all) => {
                  const now = new Date().toISOString();
                  const known = all.find((item) => item.id === turn.conversation_id);
                  const item = known ?? { id: turn.conversation_id, title: question };
                  return [{ ...item, updated_at: now }, ...all.filter((old) => old !== known)];
                });
              } else if (event.type === "stage") {
                setStage(event.stage);
              } else if (event.type === "text") {
                change((turn) => ({ ...turn, answer: turn.answer + event.text }));
              } else {
                finished = true;
                change(() => event.turn);
              }
            },
            controller.signal,
          );
          break;
        } catch (error) {
          // The server may need a moment to notice that the answer before was stopped.
          const isEarly = error instanceof ApiError && error.code === "STILL_WRITING";
          if (!isEarly || attempt === 4 || controller.signal.aborted) throw error;
          await wait(1000);
        }
      }
    } catch (error) {
      if (!controller.signal.aborted && isCurrent()) report(error);
    } finally {
      running.current = null;
      setStage(null);
    }
    if (accepted && !finished) {
      // Stopped, or the connection broke. The server never counts such an answer as complete.
      change((turn) => ({
        ...turn,
        status: "stopped",
        answer: turn.answer.replace(/\s*\[C?[\d, C]*\]?/g, ""),
      }));
    }
    return accepted;
  }

  return {
    conversations,
    currentId,
    turns,
    stage,
    problem,
    open,
    startNew,
    remove,
    ask,
    stop: () => running.current?.abort(),
  };
}
