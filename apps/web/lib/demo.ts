/** True for the public demo website. Set when the website is built. */
export const DEMO = process.env.NEXT_PUBLIC_DEMO === "1";

/** Guests have an account without a password, which is deleted after a day. */
export function isGuest({ email }: { email: string }): boolean {
  return email.endsWith("@demo.invalid");
}

/** AI requests per person and day. The same numbers as in backend/app/ai/gateway.py. */
export const AI_REQUESTS_PER_DAY = DEMO ? 25 : 60;

/** Their license allows us to show them, if we name the authors, the source and our changes. */
export const DEMO_PAPERS = [
  { title: "ReAct", authors: "Yao et al.", arxiv: "2210.03629" },
  { title: "Self-RAG", authors: "Asai et al.", arxiv: "2310.11511" },
  { title: "Direct Preference Optimization", authors: "Rafailov et al.", arxiv: "2305.18290" },
];

type Waiting = { patience?: number; pause?: number };

/**
 * The free server sleeps when nobody uses it, and needs a moment to start.
 * Returns whether it answers in the end.
 */
export async function waitUntilAwake({ patience = 120_000, pause = 3_000 }: Waiting = {}): Promise<boolean> {
  const end = Date.now() + patience;
  while (Date.now() < end) {
    try {
      const response = await fetch("/api/v1/health", { cache: "no-store", signal: AbortSignal.timeout(60_000) });
      if (response.ok) return true;
    } catch {
      // Still asleep: try again.
    }
    await new Promise((resolve) => setTimeout(resolve, pause));
  }
  return false;
}
