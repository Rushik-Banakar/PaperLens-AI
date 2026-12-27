"use client";

import {
  Columns3,
  Compass,
  LayoutDashboard,
  Library,
  type LucideIcon,
  Network,
  NotebookPen,
  PanelLeft,
  Settings,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";
import { DEMO } from "@/lib/demo";
import { DemoNote } from "./demo";
import { useSession } from "./session";
import { SignOutButton } from "./sign-out-button";
import { Logo, PageLoading } from "./ui";

// Only pages that exist. Each later feature adds its own entry.
const PAGES: { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/library", label: "Research Library", icon: Library },
  { href: "/discover", label: "Discover Papers", icon: Compass },
  { href: "/compare", label: "Compare Papers", icon: Columns3 },
  { href: "/graph", label: "Knowledge Graph", icon: Network },
  { href: "/notes", label: "My Notes", icon: NotebookPen },
  { href: "/settings", label: "Settings", icon: Settings },
];

/** The sidebar and top bar around every signed-in page. */
export function WorkspaceShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { profile } = useSession();
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const needsOnboarding = profile.proficiency === null;
  useEffect(() => {
    if (needsOnboarding) router.replace("/onboarding");
  }, [needsOnboarding, router]);
  if (needsOnboarding) return <PageLoading />;

  const currentPage = PAGES.find((page) => `${pathname}/`.startsWith(`${page.href}/`));
  const links = PAGES.map(({ href, label, icon: Icon }) => (
    <Link
      key={href}
      href={href}
      aria-current={href === currentPage?.href ? "page" : undefined}
      className={`flex items-center gap-3 rounded-md border px-2 py-2 text-xs font-medium transition-colors md:px-3 md:text-sm ${
        href === currentPage?.href
          ? "border-line bg-background text-ink"
          : "border-transparent text-secondary hover:bg-background hover:text-ink"
      }`}
    >
      <Icon aria-hidden="true" className="hidden size-4 shrink-0 md:block" strokeWidth={1.75} />
      {label}
    </Link>
  ));

  return (
    <div className="flex min-h-screen">
      {sidebarOpen && (
        <aside
          id="sidebar"
          className="sticky top-0 hidden h-screen w-56 shrink-0 flex-col border-r border-line bg-surface md:flex"
        >
          <div className="flex h-14 shrink-0 items-center border-b border-line px-4">
            <Logo />
          </div>
          <nav aria-label="Main sections" className="flex flex-1 flex-col gap-1 p-3">
            {links}
          </nav>
          <div className="flex items-center gap-3 border-t border-line p-4">
            <span
              aria-hidden="true"
              className="flex size-8 shrink-0 items-center justify-center rounded-full border border-line bg-background text-label"
            >
              {initials(profile.display_name)}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-label">{profile.display_name}</span>
              <span className="block truncate text-small text-secondary">{DEMO ? "Deleted after a day" : profile.email}</span>
            </span>
          </div>
        </aside>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 border-b border-line bg-surface">
          <div className="flex h-14 items-center justify-between gap-4 px-4 md:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                aria-label="Navigation sidebar"
                aria-expanded={sidebarOpen}
                aria-controls="sidebar"
                onClick={() => setSidebarOpen(!sidebarOpen)}
                className="hidden size-8 items-center justify-center rounded-md border border-line text-secondary hover:bg-background hover:text-ink md:inline-flex"
              >
                <PanelLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
              </button>
              <span className="truncate text-small">
                <span className="text-secondary">Workspace / </span>
                {currentPage?.label}
              </span>
            </div>
            <SignOutButton />
          </div>
          {/* Small screens have no sidebar, so the links go here. */}
          <nav
            aria-label="Main sections"
            className="flex gap-1 overflow-x-auto whitespace-nowrap border-t border-line p-2 md:hidden"
          >
            {links}
          </nav>
        </header>
        {DEMO && <DemoNote />}
        <main className="flex-1 p-4 sm:p-6 md:p-8">{children}</main>
      </div>
    </div>
  );
}

function initials(name: string): string {
  const words = name.trim().split(/\s+/);
  const letters = words.length > 1 ? [words[0], words[words.length - 1]] : words;
  return letters.map((word) => [...word][0].toUpperCase()).join("");
}
