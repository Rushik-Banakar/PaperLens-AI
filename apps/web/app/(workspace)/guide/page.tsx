import type { Metadata } from "next";
import { Guide } from "@/components/guide";

export const metadata: Metadata = { title: "Guide" };

export default function GuidePage() {
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-8">
      <header className="flex flex-col gap-1">
        <h1 className="text-headline">What each section does</h1>
        <p className="text-secondary">Pick a section to see what it is for and how to use it.</p>
      </header>
      <section className="rounded-xl border border-line bg-surface p-4 md:p-6">
        <Guide withLinks />
      </section>
    </div>
  );
}
