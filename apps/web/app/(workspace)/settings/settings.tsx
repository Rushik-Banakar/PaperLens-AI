"use client";

import { type FormEvent, type ReactNode, useState } from "react";
import { ConsentSwitch } from "@/components/consent-switch";
import { useSession } from "@/components/session";
import { SignOutButton } from "@/components/sign-out-button";
import { ThemeButton } from "@/components/theme-button";
import { TopicPicker } from "@/components/topic-picker";
import { Button, ErrorNote, Field, INPUT } from "@/components/ui";
import { ApiError, getProfile, type Proficiency, type Profile, updateProfile } from "@/lib/api";
import { isGuest } from "@/lib/demo";
import { PROFICIENCY_OPTIONS } from "@/lib/profile-options";
import { DeleteAccount } from "./delete-account";
import { MemorySettings } from "./memory";

function editable(profile: Profile) {
  return {
    display_name: profile.display_name,
    proficiency: profile.proficiency ?? "intermediate",
    interests: profile.interests,
    external_ai_consent: profile.external_ai_consent,
  };
}

export function Settings() {
  const { profile, setProfile, explainError } = useSession();
  const [draft, setDraft] = useState(() => editable(profile));
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [problem, setProblem] = useState("");

  const changed = JSON.stringify(draft) !== JSON.stringify(editable(profile));

  function edit(changes: Partial<typeof draft>) {
    setDraft({ ...draft, ...changes });
    setSaved(false);
  }

  function show(latest: Profile) {
    setProfile(latest);
    setDraft(editable(latest));
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setSaved(false);
    setProblem("");
    try {
      show(await updateProfile(profile.revision, draft));
      setSaved(true);
    } catch (error) {
      if (error instanceof ApiError && error.code === "VERSION_CONFLICT") {
        await showLatest();
      } else {
        setProblem(explainError(error));
      }
    } finally {
      setBusy(false);
    }
  }

  async function showLatest() {
    try {
      show(await getProfile());
      setProblem("Your settings were changed somewhere else. The latest version is now shown.");
    } catch (error) {
      setProblem(explainError(error));
    }
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8">
      <form onSubmit={save} className="flex flex-col gap-8">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
          <div className="flex flex-col gap-1">
            <h1 className="text-headline">Profile and Settings</h1>
            <p className="text-secondary">Manage your profile, AI preferences, learning memory, and account.</p>
          </div>
          <div className="flex items-center gap-3">
            <span role="status" className="text-small text-success">
              {saved && "Saved"}
            </span>
            <Button type="submit" busy={busy} disabled={!changed}>
              Save Changes
            </Button>
          </div>
        </header>

        <ErrorNote>{problem}</ErrorNote>

        <Section title="Profile" text="Your academic background helps tailor explanations.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              id="display-name"
              label="Display name"
              value={draft.display_name}
              onChange={(event) => edit({ display_name: event.target.value })}
              autoComplete="name"
              maxLength={80}
              required
            />
            {!isGuest(profile) && <Field id="email" label="Email address" value={profile.email} readOnly />}
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="proficiency" className="text-label">
              Technical proficiency
            </label>
            <select
              id="proficiency"
              value={draft.proficiency}
              onChange={(event) => edit({ proficiency: event.target.value as Proficiency })}
              className={`${INPUT} sm:w-64`}
            >
              {PROFICIENCY_OPTIONS.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-2">
            <span className="text-label">Research interests</span>
            <TopicPicker selected={draft.interests} onChange={(interests) => edit({ interests })} />
          </div>
        </Section>

        <Section title="AI Preferences" text="Choose whether AI features may use outside models.">
          <ConsentSwitch
            checked={draft.external_ai_consent}
            onChange={(external_ai_consent) => edit({ external_ai_consent })}
          />
        </Section>
      </form>

      <Section
        title="Privacy and Memory"
        text="Inspect, edit, or delete what PaperLens AI remembers about your learning. Changes here are saved at once."
      >
        <MemorySettings />
      </Section>

      <Section title="Appearance" text="This is saved on this device.">
        <Row title="Light or dark" text="Until you choose, it follows your computer.">
          <ThemeButton />
        </Row>
      </Section>

      <Section title="Account" text="Manage your session and your account.">
        <Row title="Session" text="Sign out of PaperLens AI on this device.">
          <SignOutButton />
        </Row>
        {!isGuest(profile) && (
          <Row
            title="Delete account"
            text="Permanently remove your account and everything in it. This cannot be undone."
          >
            <DeleteAccount />
          </Row>
        )}
      </Section>
    </div>
  );
}

type SectionProps = { title: string; text: string; children: ReactNode };

function Section({ title, text, children }: SectionProps) {
  return (
    <section className="flex flex-col gap-4 rounded-xl border border-line bg-surface p-6">
      <header className="flex flex-col gap-1 border-b border-line pb-3">
        <h2 className="text-title">{title}</h2>
        <p className="text-small text-secondary">{text}</p>
      </header>
      {children}
    </section>
  );
}

function Row({ title, text, children }: SectionProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 py-2">
      <div className="flex flex-col">
        <h3 className="text-label">{title}</h3>
        <p className="text-small text-secondary">{text}</p>
      </div>
      {children}
    </div>
  );
}
