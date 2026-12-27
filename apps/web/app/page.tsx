import {
  BookOpen,
  BookOpenText,
  type LucideIcon,
  MousePointerClick,
  NotebookPen,
  Quote,
} from "lucide-react";
import Link from "next/link";
import { DemoCredits, StartDemo } from "@/components/demo";
import { ReaderPreview } from "@/components/reader-preview";
import { buttonClass, Logo } from "@/components/ui";
import { DEMO } from "@/lib/demo";

// Only what version 1 offers. Later features join this list when they are built.
const FEATURES: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: BookOpenText,
    title: "Interactive research reading",
    text: "Distraction-free serif typography, structured section outlines, and comfortable line measures tailored for multi-hour reading sessions.",
  },
  {
    icon: MousePointerClick,
    title: "Contextual concept explanations",
    text: "Hover highlighted domain terms directly inside the prose to view concise, paper-aware definitions without losing your place.",
  },
  {
    icon: Quote,
    title: "Citation-grounded AI assistant",
    text: "Ask technical questions in the side panel and inspect answers tied directly to the sections they came from.",
  },
  {
    icon: NotebookPen,
    title: "Notes beside the text",
    text: "Write notes and save bookmarks while you read, and pick up again exactly where you stopped.",
  },
];

const STEPS = [
  {
    title: "Upload a research paper.",
    text: "Drop in a PDF or paste an arXiv link. PaperLens structures sections, figures, and references into a clean reading view.",
  },
  {
    title: "Explore and understand concepts.",
    text: "Hover technical terms for instant context, and ask citation-grounded questions alongside the text.",
  },
  {
    title: "Build your technical knowledge.",
    text: "Keep your notes, bookmarks, and papers together in one library as your understanding grows.",
  },
];

export default function LandingPage() {
  return (
    <>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-8">
          <Logo />
          <nav aria-label="Page sections" className="hidden gap-8 text-sm font-medium text-secondary md:flex">
            <a href="#features" className="hover:text-ink">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-ink">
              How It Works
            </a>
          </nav>
          {!DEMO && (
            <div className="flex items-center gap-2">
              <Link href="/sign-in" className={buttonClass("quiet", "whitespace-nowrap max-sm:px-2")}>
                Sign In
              </Link>
              <Link href="/sign-up" className={buttonClass("primary", "whitespace-nowrap max-sm:hidden")}>
                Get Started
              </Link>
            </div>
          )}
        </div>
      </header>

      <main>
        <section className="mx-auto flex max-w-6xl flex-col items-center px-4 pb-12 pt-16 sm:px-8">
          <h1 className="text-balance text-center text-[28px] font-semibold leading-9 md:text-display">
            Understand research. Not just read it.
          </h1>
          <p className="mt-4 text-pretty text-center text-secondary">
            An intelligent research and learning workspace for AI and machine learning engineers.
          </p>
          {DEMO ? (
            <StartDemo />
          ) : (
            <Link href="/sign-up" className={buttonClass("primary", "mt-6")}>
              Get Started
            </Link>
          )}
          <ReaderPreview />
        </section>

        <section id="features" className="border-y border-line bg-surface">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-8">
            <h2 className="text-headline">Built for deep technical comprehension</h2>
            <p className="mt-2 max-w-2xl text-secondary">
              Every tool in PaperLens AI is designed to keep you anchored in the primary text while
              clarifying its ideas.
            </p>
            <ul className="mt-12 grid gap-6 md:grid-cols-2">
              {FEATURES.map(({ icon: Icon, title, text }) => (
                <li key={title} className="rounded-lg border border-line bg-background p-6">
                  <span className="inline-flex size-9 items-center justify-center rounded-md border border-line bg-surface text-accent">
                    <Icon aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  </span>
                  <h3 className="mt-3 text-title">{title}</h3>
                  <p className="mt-2 text-small text-secondary">{text}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="how-it-works" className="mx-auto max-w-6xl px-4 py-16 sm:px-8">
          <h2 className="text-headline">How it works</h2>
          <p className="mt-2 text-secondary">
            Move from raw PDF to lasting technical clarity in three focused steps.
          </p>
          <ol className="mt-12 grid gap-6 md:grid-cols-3">
            {STEPS.map(({ title, text }, index) => (
              <li key={title} className="rounded-lg border border-line bg-surface p-6">
                <span className="font-mono text-xs text-secondary">Step {index + 1}</span>
                <h3 className="mt-3 text-title">{title}</h3>
                <p className="mt-2 text-small text-secondary">{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </main>

      <footer className="border-t border-line bg-surface">
        <p className="mx-auto flex max-w-7xl items-center gap-2 px-4 py-6 text-small sm:px-8">
          <BookOpen aria-hidden="true" className="size-4 text-accent" strokeWidth={1.75} />
          <span className="font-medium">PaperLens AI</span>
          <span className="text-secondary">© 2026</span>
        </p>
        {DEMO && (
          <div className="mx-auto max-w-7xl px-4 pb-6 sm:px-8">
            <DemoCredits />
          </div>
        )}
      </footer>
    </>
  );
}
