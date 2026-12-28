/** Small building blocks shared by every screen. */

import { BookOpen, CircleAlert, LoaderCircle } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

const BUTTON =
  "inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60";

const BUTTON_STYLES = {
  primary: "bg-accent text-on-accent hover:bg-accent-hover",
  secondary: "border border-line bg-surface text-ink hover:border-line-strong hover:bg-background",
  quiet: "text-secondary hover:bg-background hover:text-ink",
  danger: "bg-error text-on-error hover:bg-error-ink",
};

type ButtonStyle = keyof typeof BUTTON_STYLES;

/** For links that look like buttons. */
export function buttonClass(style: ButtonStyle = "primary", extra = ""): string {
  return `${BUTTON} ${BUTTON_STYLES[style]} ${extra}`;
}

type ButtonProps = ComponentProps<"button"> & { look?: ButtonStyle; busy?: boolean };

export function Button({
  look = "primary",
  busy = false,
  type = "button",
  className = "",
  disabled,
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      type={type}
      disabled={disabled || busy}
      aria-busy={busy}
      className={buttonClass(look, className)}
    >
      {busy && <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

export const INPUT =
  "w-full rounded-md border border-line bg-surface px-3 py-2 text-body text-ink placeholder:text-secondary";

type FieldProps = ComponentProps<"input"> & { id: string; label: string; hint?: string };

export function Field({ id, label, hint, className = "", ...rest }: FieldProps) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-label">
        {label}
      </label>
      <input
        {...rest}
        id={id}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={`${INPUT} read-only:bg-background ${className}`}
      />
      {hint && (
        <p id={`${id}-hint`} className="text-small text-secondary">
          {hint}
        </p>
      )}
    </div>
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p
      role="alert"
      className="flex items-start gap-2 rounded-md bg-error-soft px-3 py-2 text-small text-error-ink"
    >
      <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span>{children}</span>
    </p>
  );
}

export function Logo() {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-md border border-line bg-surface text-accent">
        <BookOpen aria-hidden="true" className="size-4" strokeWidth={1.75} />
      </span>
      <span className="whitespace-nowrap text-title">PaperLens AI</span>
    </span>
  );
}

export function PageLoading() {
  return (
    <p role="status" className="flex min-h-screen items-center justify-center gap-2 text-secondary">
      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
      Loading
    </p>
  );
}
