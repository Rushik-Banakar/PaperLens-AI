"use client";

import { type ReactNode, useEffect, useRef } from "react";

type ModalProps = { title: string; busy: boolean; onClose: () => void; children: ReactNode };

/** A dialog that is open for as long as it is rendered. While busy, Escape does not close it. */
export function Modal({ title, busy, onClose, children }: ModalProps) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-labelledby="modal-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-lg rounded-xl border border-line bg-surface text-ink backdrop:bg-shade/50"
    >
      <h2 id="modal-title" className="border-b border-line px-6 py-4 text-title">
        {title}
      </h2>
      {children}
    </dialog>
  );
}
