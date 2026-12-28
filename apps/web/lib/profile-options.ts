import type { Proficiency } from "./api";

/** Choices shown in both onboarding and settings. */

export const PROFICIENCY_OPTIONS: { value: Proficiency; label: string; description: string }[] = [
  {
    value: "beginner",
    label: "Beginner",
    description:
      "Building foundational ML literacy; prefer intuitive summaries and step-by-step definitions.",
  },
  {
    value: "intermediate",
    label: "Intermediate",
    description: "Familiar with core architectures; want concise derivations and empirical context.",
  },
  {
    value: "advanced",
    label: "Advanced",
    description:
      "Active researcher or ML engineer; prefer formal notation, proofs, and minimal scaffolding.",
  },
];

export const TOPICS = [
  "Machine Learning",
  "Deep Learning",
  "Natural Language Processing",
  "Computer Vision",
  "Generative AI",
  "Agentic AI",
  "Reinforcement Learning",
  "Transformers",
];

export const AI_CONSENT = {
  label: "External model processing consent",
  description:
    "Allow relevant paper excerpts to be processed by external AI models when AI features are invoked.",
  details:
    "Excerpts, pictures of equations, figures and tables, your questions, and your notes in the learning memory go to free AI providers (Groq and Cloudflare), which may keep them for a while under their own terms. Leave this off for confidential papers.",
};
