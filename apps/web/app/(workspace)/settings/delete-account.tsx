"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useRef, useState } from "react";
import { PasswordField } from "@/components/password-field";
import { useSession } from "@/components/session";
import { Button, ErrorNote } from "@/components/ui";
import { deleteAccount } from "@/lib/api";

/** Asks for the password, so nobody can delete an account left open on a shared computer. */
export function DeleteAccount() {
  const router = useRouter();
  const { explainError } = useSession();
  const dialog = useRef<HTMLDialogElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("password"));
    setBusy(true);
    setProblem("");
    try {
      await deleteAccount(password);
      router.replace("/");
    } catch (error) {
      setProblem(explainError(error));
      setBusy(false);
    }
  }

  function clear() {
    form.current?.reset(); // Do not leave a typed password in the page.
    setProblem("");
  }

  function cancel() {
    clear();
    dialog.current?.close();
  }

  return (
    <>
      <Button look="danger" onClick={() => dialog.current?.showModal()}>
        Delete account
      </Button>
      <dialog
        ref={dialog}
        aria-labelledby="delete-heading"
        onClose={clear} // Closed with the Escape key.
        className="m-auto w-[calc(100%-2rem)] max-w-md rounded-xl border border-line bg-surface p-6 text-ink backdrop:bg-shade/50"
      >
        <form ref={form} method="post" onSubmit={submit} className="flex flex-col gap-4">
          <h2 id="delete-heading" className="text-title">
            Delete your account?
          </h2>
          <p className="text-secondary">
            This permanently deletes your account and everything in it. It cannot be undone.
          </p>
          <PasswordField
            id="delete-password"
            name="password"
            label="Enter your password to confirm"
            autoComplete="current-password"
            maxLength={128}
            required
          />
          <ErrorNote>{problem}</ErrorNote>
          <div className="flex justify-end gap-3">
            <Button look="secondary" disabled={busy} onClick={cancel}>
              Cancel
            </Button>
            <Button type="submit" look="danger" busy={busy}>
              Delete account
            </Button>
          </div>
        </form>
      </dialog>
    </>
  );
}
