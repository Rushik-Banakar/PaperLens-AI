"use client";

import Link from "next/link";
import { type KeyboardEvent, useRef, useState } from "react";
import { GUIDE, type GuidePart } from "@/lib/guide";
import { PAGES } from "./pages";
import { buttonClass } from "./ui";

/** Choose a section, read what it does. "withLinks" is for people who are signed in. */
export function Guide({ withLinks = false }: { withLinks?: boolean }) {
  const [selected, setSelected] = useState(0);
  const tabs = useRef<HTMLDivElement>(null);
  const part = GUIDE[selected];

  function onKeyDown(event: KeyboardEvent) {
    const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = (selected + step + GUIDE.length) % GUIDE.length;
    setSelected(next);
    tabs.current?.querySelectorAll("button")[next].focus();
  }

  return (
    <div className="grid gap-4 md:grid-cols-[15rem_minmax(0,1fr)] md:gap-9">
      <div
        ref={tabs}
        role="tablist"
        aria-label="Sections"
        aria-orientation="vertical"
        onKeyDown={onKeyDown}
        className="flex gap-1 overflow-x-auto p-0.5 md:flex-col"
      >
        {PAGES.map(({ href, label, icon: Icon }, index) => (
          <button
            key={href}
            id={`guide-tab-${index}`}
            type="button"
            role="tab"
            aria-selected={index === selected}
            aria-controls="guide-part"
            tabIndex={index === selected ? 0 : -1}
            onClick={() => setSelected(index)}
            className={`flex items-center gap-3 whitespace-nowrap rounded-lg px-3 py-2.5 text-left text-sm font-medium ${
              index === selected
                ? "bg-highlight text-ink"
                : "text-secondary hover:bg-background hover:text-ink"
            }`}
          >
            <Icon aria-hidden="true" className="size-4 shrink-0" strokeWidth={1.75} />
            {label}
          </button>
        ))}
      </div>
      <div
        id="guide-part"
        role="tabpanel"
        aria-labelledby={`guide-tab-${selected}`}
        className="flex flex-col gap-5 rounded-xl border border-line bg-background p-6 md:min-h-80 md:p-8"
      >
        <Part part={part} />
        {withLinks && (
          <Link href={part.href} className={buttonClass("secondary", "self-start")}>
            Open {part.title}
          </Link>
        )}
      </div>
    </div>
  );
}

function Part({ part }: { part: GuidePart }) {
  return (
    <>
      <div>
        <h3 className="text-xl font-semibold">{part.title}</h3>
        <p className="mt-1.5 max-w-[60ch] text-[15px] leading-6 text-secondary">{part.text}</p>
      </div>
      <div>
        <h4 className="text-small font-semibold">How to use it</h4>
        <ol className="mt-2 flex max-w-[65ch] list-decimal flex-col gap-1.5 pl-5 marker:font-semibold marker:text-accent">
          {part.steps.map((step) => (
            <li key={step} className="pl-1">
              {step}
            </li>
          ))}
        </ol>
      </div>
      <div>
        <h4 className="text-small font-semibold">Good for</h4>
        <p className="mt-1 text-secondary">{part.goodFor}</p>
      </div>
    </>
  );
}
