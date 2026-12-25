"use client";

import { Check } from "lucide-react";
import { TOPICS } from "@/lib/profile-options";

type TopicPickerProps = { selected: string[]; onChange: (topics: string[]) => void };

export function TopicPicker({ selected, onChange }: TopicPickerProps) {
  // Keep showing saved topics even if they are no longer in our list.
  const topics = [...new Set([...TOPICS, ...selected])];
  return (
    <div role="group" aria-label="Research topics" className="flex flex-wrap gap-2">
      {topics.map((topic) => {
        const active = selected.includes(topic);
        return (
          <button
            key={topic}
            type="button"
            aria-pressed={active}
            onClick={() =>
              onChange(active ? selected.filter((item) => item !== topic) : [...selected, topic])
            }
            className={`inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium transition-colors ${
              active
                ? "border-accent bg-highlight"
                : "border-line bg-surface hover:border-line-strong hover:bg-background"
            }`}
          >
            {active && <Check aria-hidden="true" className="size-3.5 text-accent" />}
            {topic}
          </button>
        );
      })}
    </div>
  );
}
