"use client";

import { Eye, EyeOff } from "lucide-react";
import { type ComponentProps, useState } from "react";
import { Field } from "./ui";

/** A password box with a button to show what was typed. */
export function PasswordField(props: ComponentProps<typeof Field>) {
  const [visible, setVisible] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  return (
    <div className="relative">
      <Field {...props} type={visible ? "text" : "password"} className="pr-10" />
      <button
        type="button"
        aria-label={visible ? "Hide password" : "Show password"}
        onClick={() => setVisible(!visible)}
        className="absolute right-1 top-6 rounded-md p-2 text-secondary hover:text-ink"
      >
        <Icon aria-hidden="true" className="size-4" strokeWidth={1.75} />
      </button>
    </div>
  );
}
