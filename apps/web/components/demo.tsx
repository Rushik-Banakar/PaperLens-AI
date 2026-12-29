"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { errorMessage, startDemo } from "@/lib/api";
import { DEMO_PAPERS, waitUntilAwake } from "@/lib/demo";
import { Button, ErrorNote } from "./ui";

/** Opens the workspace with a guest account. */
export function StartDemo({ className = "" }: { className?: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  // Wake the free server while the visitor is still reading.
  useEffect(() => void waitUntilAwake(), []);

  async function start() {
    setBusy(true);
    setProblem("");
    try {
      if (!(await waitUntilAwake())) throw new Error("asleep");
      await startDemo();
      router.push("/dashboard");
    } catch (error) {
      setProblem(errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      <Button look="secondary" busy={busy} onClick={start}>
        Look around as a guest
      </Button>
      {busy && (
        <p role="status" className="max-w-xs text-small">
          Starting the free server. This can take half a minute if nobody was here recently.
        </p>
      )}
      <ErrorNote>{problem}</ErrorNote>
    </div>
  );
}

/** What a guest agrees to by pressing the button. */
export function GuestTerms({ className = "" }: { className?: string }) {
  return (
    <p className={`text-pretty text-small text-secondary ${className}`}>
      Guests need no email, and everything they do is deleted after a day. Your questions and short
      passages of the papers go to external AI services (Groq and Cloudflare), so please do not enter
      anything private.
    </p>
  );
}

export function DemoNote({ isGuest }: { isGuest: boolean }) {
  return (
    <p className="border-b border-line bg-highlight px-4 py-2 text-small md:px-6">
      {isGuest ? (
        <>
          You are a <span className="font-medium">guest</span>.{" "}
          <Link href="/sign-up" className="font-medium underline">
            Create an account
          </Link>{" "}
          to keep your notes. A new account starts fresh.
        </>
      ) : (
        "This online version starts with three papers. You can add more from arXiv."
      )}{" "}
      Uploading PDFs only works in the version you run yourself.
    </p>
  );
}

/** What the license of the demo papers (CC BY 4.0) asks for. */
export function DemoCredits() {
  return (
    <p className="text-small text-secondary">
      Demo papers:{" "}
      {DEMO_PAPERS.map(({ title, authors, arxiv }) => (
        <span key={arxiv}>
          <a
            href={`https://arxiv.org/abs/${arxiv}`}
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-ink"
          >
            {title}
          </a>{" "}
          ({authors}),{" "}
        </span>
      ))}
      used under{" "}
      <a
        href="https://creativecommons.org/licenses/by/4.0/"
        target="_blank"
        rel="noopener noreferrer"
        className="underline hover:text-ink"
      >
        CC BY 4.0
      </a>
      . We converted the PDFs into this reading view and added AI explanations. The authors have not
      checked or approved them.
    </p>
  );
}
