import { BookOpen } from "lucide-react";
import Link from "next/link";
import { DemoCredits, GuestTerms, StartDemo } from "@/components/demo";
import { Guide } from "@/components/guide";
import { ReaderPreview } from "@/components/reader-preview";
import { ThemeButton } from "@/components/theme-button";
import { buttonClass, Logo } from "@/components/ui";
import { DEMO } from "@/lib/demo";

const STEPS = [
  {
    title: "Open a paper",
    text: DEMO
      ? "Three papers are ready to read, and you can add others from arXiv. PaperLens turns them into a clean page."
      : "Add a PDF or paste an arXiv link. PaperLens turns it into a clean page with sections and figures.",
  },
  {
    title: "Ask while you read",
    text: "Point at a marked word to see its meaning, or ask a question. Every answer links to its place in the paper.",
  },
  {
    title: "Build on it",
    text: "Compare it with other papers, write example code for the method, and keep your notes together.",
  },
];

export default function LandingPage() {
  return (
    <>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-8">
          <Logo />
          <nav
            aria-label="Page sections"
            className="hidden gap-7 text-sm font-medium text-secondary md:flex"
          >
            <a href="#inside" className="hover:text-ink">
              What&apos;s inside
            </a>
            <a href="#how-it-works" className="hover:text-ink">
              How it works
            </a>
          </nav>
          <div className="flex items-center gap-2">
            <ThemeButton />
            <Link href="/sign-in" className={buttonClass("quiet", "whitespace-nowrap max-sm:px-2")}>
              Sign in
            </Link>
            <Link href="/sign-up" className={buttonClass("primary", "whitespace-nowrap max-sm:hidden")}>
              Sign up
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-16 pt-12 sm:px-8 lg:grid-cols-[5fr_6fr] lg:gap-14 lg:pb-20 lg:pt-16">
          <div>
            <h1 className="text-balance text-[32px] font-semibold leading-[1.15] tracking-tight md:text-[44px]">
              Understand research. Not just read it.
            </h1>
            <p className="mt-4 max-w-[44ch] text-pretty text-[17px] leading-7 text-secondary">
              Open a paper, point at any word you don&apos;t know, and ask questions. Every answer
              shows where in the paper it comes from.
            </p>
            <div className="mt-6 flex flex-wrap items-start gap-3">
              <Link href="/sign-up" className={buttonClass("primary")}>
                Create an account
              </Link>
              {DEMO && <StartDemo />}
            </div>
            {DEMO && <GuestTerms className="mt-4 max-w-md" />}
          </div>
          <ReaderPreview />
        </section>

        <section id="inside" className="scroll-mt-4 border-y border-line bg-surface">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-8">
            <h2 className="text-headline">What&apos;s inside</h2>
            <p className="mb-8 mt-1.5 text-secondary">
              Pick a section to see what it does and how to use it.
            </p>
            <Guide />
          </div>
        </section>

        <section id="how-it-works" className="mx-auto max-w-6xl scroll-mt-4 px-4 py-16 sm:px-8">
          <h2 className="text-headline">How it works</h2>
          <ol className="mt-8 grid gap-8 md:grid-cols-3 md:gap-10">
            {STEPS.map(({ title, text }, index) => (
              <li key={title} className="border-t-2 border-accent pt-4">
                <h3 className="text-title">
                  {index + 1}. {title}
                </h3>
                <p className="mt-1.5 text-pretty text-secondary">{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </main>

      <footer className="border-t border-line bg-surface">
        <p className="mx-auto flex max-w-6xl flex-wrap items-center gap-2 px-4 py-6 text-small sm:px-8">
          <BookOpen aria-hidden="true" className="size-4 text-accent" strokeWidth={1.75} />
          <span className="font-medium">PaperLens AI</span>
          <span className="text-secondary">© 2026</span>
          <a
            href="https://github.com/Rushik-Banakar/PaperLens-AI"
            target="_blank"
            rel="noopener noreferrer"
            className="ml-auto text-secondary underline hover:text-ink"
          >
            Code on GitHub
          </a>
        </p>
        {DEMO && (
          <div className="mx-auto max-w-6xl px-4 pb-6 sm:px-8">
            <DemoCredits />
          </div>
        )}
      </footer>
    </>
  );
}
