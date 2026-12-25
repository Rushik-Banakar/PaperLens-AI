"use client";

import { AI_CONSENT } from "@/lib/profile-options";

type ConsentSwitchProps = { checked: boolean; onChange: (checked: boolean) => void };

/** Permission to send paper excerpts to an outside AI provider. Off unless the user turns it on. */
export function ConsentSwitch({ checked, onChange }: ConsentSwitchProps) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="flex flex-col gap-1">
        <span id="consent-label" className="text-label">
          {AI_CONSENT.label}
        </span>
        <span id="consent-text" className="text-small text-secondary">
          {AI_CONSENT.description} {AI_CONSENT.details}
        </span>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby="consent-label"
        aria-describedby="consent-text"
        onClick={() => onChange(!checked)}
        className={`flex h-6 w-10 shrink-0 items-center rounded-full p-1 transition-colors ${
          checked ? "justify-end bg-accent" : "justify-start bg-secondary"
        }`}
      >
        <span className="size-4 rounded-full bg-surface" />
      </button>
    </div>
  );
}
