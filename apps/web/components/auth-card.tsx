"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { errorMessage, type Profile } from "@/lib/api";
import { DEMO, waitUntilAwake } from "@/lib/demo";
import { GuestTerms, StartDemo } from "./demo";
import { Button, ErrorNote } from "./ui";

type AuthCardProps = {
  title: string;
  subtitle: string;
  submitLabel: string;
  /** Sends the form and returns the signed-in user's profile. */
  onSubmit: (form: FormData) => Promise<Profile>;
  other: { question: string; label: string; href: string };
  children: ReactNode;
};

export function AuthCard({ title, subtitle, submitLabel, onSubmit, other, children }: AuthCardProps) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  // Online, wake the free server while the visitor is still typing.
  useEffect(() => {
    if (DEMO) void waitUntilAwake();
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem("");
    try {
      if (DEMO) await waitUntilAwake();
      const profile = await onSubmit(form);
      router.replace(profile.proficiency ? "/dashboard" : "/onboarding");
    } catch (error) {
      setProblem(errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <>
      {/* "post" keeps the password out of the address bar if JavaScript has not loaded yet. */}
      <form
        method="post"
        onSubmit={submit}
        className="flex w-full max-w-md flex-col gap-6 rounded-xl border border-line bg-surface p-6 sm:p-8"
      >
        <header className="flex flex-col gap-1">
          <h1 className="text-headline">{title}</h1>
          <p className="text-secondary">{subtitle}</p>
        </header>
        <div className="flex flex-col gap-4">{children}</div>
        <ErrorNote>{problem}</ErrorNote>
        <Button type="submit" busy={busy}>
          {submitLabel}
        </Button>
      </form>
      <p className="text-small text-secondary">
        {other.question}{" "}
        <Link href={other.href} className="ml-1 text-label text-ink hover:underline">
          {other.label}
        </Link>
      </p>
      {DEMO && (
        <div className="flex w-full max-w-md flex-col gap-3">
          <p
            aria-hidden="true"
            className="flex items-center gap-3 text-small text-secondary before:h-px before:flex-1 before:bg-line after:h-px after:flex-1 after:bg-line"
          >
            or
          </p>
          <StartDemo />
          <GuestTerms />
        </div>
      )}
    </>
  );
}
