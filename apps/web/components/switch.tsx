"use client";

import type { ReactNode } from "react";

type SwitchProps = {
  id: string;
  label: string;
  /** Explains what turning it on does. */
  children: ReactNode;
  checked: boolean;
  disabled?: boolean;
  onChange: (checked: boolean) => void;
};

export function Switch({ id, label, children, checked, disabled, onChange }: SwitchProps) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="flex flex-col gap-1">
        <span id={`${id}-label`} className="text-label">
          {label}
        </span>
        <span id={`${id}-text`} className="text-small text-secondary">
          {children}
        </span>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={`${id}-label`}
        aria-describedby={`${id}-text`}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`flex h-6 w-10 shrink-0 items-center rounded-full p-1 transition-colors disabled:opacity-60 ${
          checked ? "justify-end bg-accent" : "justify-start bg-secondary"
        }`}
      >
        <span className="size-4 rounded-full bg-surface" />
      </button>
    </div>
  );
}

type SpecialSwitchProps = Pick<SwitchProps, "checked" | "disabled" | "onChange">;

/** Permission to remember what the user says about their learning. Off by default. */
export function MemorySwitch(props: SpecialSwitchProps) {
  return (
    <Switch id="memory" label="Enable long-term learning memory" {...props}>
      Remembers which concepts you know and how you like things explained, for all your papers. Only
      what you mark or write yourself is saved. Optional and reversible.
    </Switch>
  );
}
