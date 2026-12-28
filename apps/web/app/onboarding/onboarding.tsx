"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { ConsentSwitch } from "@/components/consent-switch";
import { useSession } from "@/components/session";
import { MemorySwitch } from "@/components/switch";
import { TopicPicker } from "@/components/topic-picker";
import { Button, ErrorNote, Logo } from "@/components/ui";
import { type Proficiency, updateProfile } from "@/lib/api";
import { PROFICIENCY_OPTIONS } from "@/lib/profile-options";

const STEPS = [
  {
    name: "Background",
    label: "Your background",
    title: "Select your technical proficiency",
    text: "This calibrates how PaperLens frames mathematical notation and inline concept explanations.",
  },
  {
    name: "Interests",
    label: "Research interests",
    title: "Select topics you follow",
    text: "Choose the areas you read about most. You can change them later in settings.",
  },
  {
    name: "Preferences",
    label: "Your preferences",
    title: "Configure your reading assistant",
    text: "Both are off until you turn them on. You can change them later in settings.",
  },
];

export function Onboarding() {
  const router = useRouter();
  const { profile, setProfile, explainError } = useSession();
  const [step, setStep] = useState(0);
  const [proficiency, setProficiency] = useState<Proficiency>("intermediate");
  const [interests, setInterests] = useState<string[]>(profile.interests);
  const [consent, setConsent] = useState(false);
  const [memory, setMemory] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  // Also runs right after finishing, because saving sets the proficiency.
  const finished = profile.proficiency !== null;
  useEffect(() => {
    if (finished) router.replace("/dashboard");
  }, [finished, router]);

  function goTo(next: number) {
    flushSync(() => setStep(next)); // Update the page now, so the new heading can be focused.
    heading.current?.focus(); // Tells screen readers that a new step is showing.
  }

  async function finish(external_ai_consent: boolean, memory_enabled: boolean) {
    setBusy(true);
    setProblem("");
    try {
      const changes = { proficiency, interests, external_ai_consent, memory_enabled };
      setProfile(await updateProfile(profile.revision, changes));
    } catch (error) {
      setProblem(explainError(error));
      setBusy(false);
    }
  }

  const isLast = step === STEPS.length - 1;
  const current = STEPS[step];

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-6">
          <Logo />
          <span className="text-label text-secondary">
            Step {step + 1} of {STEPS.length}
          </span>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-6 px-4 py-12 sm:px-0">
        <ol className="grid grid-cols-3 gap-3">
          {STEPS.map(({ name }, index) => (
            <li
              key={name}
              aria-current={index === step ? "step" : undefined}
              className={`border-t-4 pt-2 text-label ${
                index <= step ? "border-accent" : "border-line text-secondary"
              }`}
            >
              {index + 1}. {name}
            </li>
          ))}
        </ol>

        <section className="flex flex-col gap-6 rounded-xl border border-line bg-surface p-6 sm:p-8">
          <header className="flex flex-col gap-1">
            <p className="text-label text-secondary">{current.label}</p>
            <h1 ref={heading} tabIndex={-1} className="text-headline outline-none">
              {current.title}
            </h1>
            <p className="text-secondary">{current.text}</p>
          </header>

          {step === 0 && (
            <div role="radiogroup" aria-label="Technical proficiency" className="flex flex-col gap-3">
              {PROFICIENCY_OPTIONS.map((option) => (
                <ProficiencyCard
                  key={option.value}
                  value={option.value}
                  label={option.label}
                  checked={option.value === proficiency}
                  onSelect={() => setProficiency(option.value)}
                >
                  {option.description}
                </ProficiencyCard>
              ))}
            </div>
          )}
          {step === 1 && <TopicPicker selected={interests} onChange={setInterests} />}
          {step === 2 && (
            <div className="flex flex-col gap-4 rounded-lg border border-line p-4">
              <ConsentSwitch checked={consent} onChange={setConsent} />
              <hr className="border-line" />
              <MemorySwitch checked={memory} onChange={setMemory} />
            </div>
          )}

          <ErrorNote>{problem}</ErrorNote>

          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            {step > 0 && (
              <Button look="secondary" disabled={busy} onClick={() => goTo(step - 1)}>
                Back
              </Button>
            )}
            {/* Skipping never turns AI processing or the memory on. */}
            <Button look="quiet" disabled={busy} onClick={() => finish(false, false)}>
              Skip for now
            </Button>
            <Button
              busy={busy}
              className="ml-auto"
              onClick={() => (isLast ? finish(consent, memory) : goTo(step + 1))}
            >
              {isLast ? "Finish Setup" : "Continue"}
            </Button>
          </footer>
        </section>
      </main>
    </div>
  );
}

type ProficiencyCardProps = {
  value: string;
  label: string;
  checked: boolean;
  onSelect: () => void;
  children: ReactNode;
};

function ProficiencyCard({ value, label, checked, onSelect, children }: ProficiencyCardProps) {
  return (
    <label
      className={`flex cursor-pointer items-center gap-3 rounded-lg border p-4 transition-colors ${
        checked ? "border-accent bg-highlight" : "border-line hover:border-line-strong"
      }`}
    >
      <input
        type="radio"
        name="proficiency"
        value={value}
        checked={checked}
        onChange={onSelect}
        className="size-4 shrink-0 accent-accent"
      />
      <span className="flex flex-col gap-1">
        <span className="text-title">{label}</span>
        <span className="text-small text-secondary">{children}</span>
      </span>
    </label>
  );
}
