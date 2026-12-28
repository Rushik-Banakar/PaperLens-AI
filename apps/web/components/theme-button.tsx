"use client";

import { Moon, Sun } from "lucide-react";
import { switchTheme } from "@/lib/theme";
import { buttonClass } from "./ui";

/** CSS chooses the icon, because the server does not know the theme. */
export function ThemeButton({ className = "" }: { className?: string }) {
  return (
    <button
      type="button"
      aria-label="Switch between light and dark"
      title="Switch between light and dark"
      onClick={() => switchTheme()}
      className={buttonClass("secondary", `!px-2.5 ${className}`)}
    >
      <Moon aria-hidden="true" className="size-4 dark:hidden" strokeWidth={1.75} />
      <Sun aria-hidden="true" className="hidden size-4 dark:block" strokeWidth={1.75} />
    </button>
  );
}
