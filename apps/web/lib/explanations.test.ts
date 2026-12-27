import { expect, test } from "vitest";
import type { Explanation } from "./api";
import { asNote, findSaved, MAX_STEPS, remember, type Step, stepTo, termKey } from "./explanations";

const EXPLANATION: Explanation = {
  id: "1",
  term: "self-attention",
  concept_key: "self attention",
  depth: "beginner",
  definition: "A definition.",
  role: "",
  example: "An example.",
  prerequisites: [],
  evidence: [],
  model: "qwen",
  created_at: "",
};

const step = (term: string): Step => ({ term, position: null });

test("knows that different spellings are the same concept", () => {
  expect(termKey(" Self-Attention ")).toBe("self attention");
  expect(termKey("Émile’s F1")).toBe("émile s f1");
});

test("finds a saved explanation by its term or by the words the user chose", () => {
  const lstm = { ...EXPLANATION, id: "2", term: "long short-term memory" };
  const saved = remember(remember([EXPLANATION], lstm, "LSTM"), lstm, "LSTMs");
  expect(saved).toHaveLength(2);
  expect(findSaved(saved, "Self Attention", "beginner")?.id).toBe("1");
  expect(findSaved(saved, "LSTM", "beginner")?.id).toBe("2");
  expect(findSaved(saved, "self-attention", "advanced")).toBeUndefined();
});

test("goes back instead of in circles", () => {
  const steps = [step("a"), step("b"), step("c")];
  expect(stepTo(steps, "B").map(({ term }) => term)).toEqual(["a", "b"]);
  expect(stepTo(steps, "d")).toHaveLength(4);
  expect(stepTo(steps, "c")).toBe(steps);
});

test("stops after a few steps", () => {
  const steps = Array.from({ length: MAX_STEPS }, (_, index) => step(`t${index}`));
  expect(stepTo(steps, "new")).toBe(steps);
});

test("says in a note that AI wrote it", () => {
  expect(asNote(EXPLANATION)).toBe(
    "self-attention (AI explanation, beginner level, qwen)\n\nA definition.\n\nExample: An example.",
  );
});
