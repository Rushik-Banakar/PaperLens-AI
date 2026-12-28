import { CircleCheck } from "lucide-react";
import type { ReactNode } from "react";

/** A still example of the reader for the landing page. The paper text is paraphrased. */
export function ReaderPreview() {
  return (
    <figure>
      <div className="rounded-xl border border-line bg-surface p-6 shadow-[0_18px_50px_-28px_rgb(76_42_150/0.45)] md:p-8">
        <p className="font-serif text-xl font-semibold">Scaled Dot-Product Attention</p>
        <p className="mt-3 font-serif text-[17px] leading-[29px]">
          Each query is compared with every key. The scores are divided by <Code>√d_k</Code>, and a{" "}
          <span className="rounded bg-highlight px-1.5 py-0.5">softmax</span> function turns them into
          weights for the values.
        </p>
        <div className="mt-5 rounded-lg bg-background p-4">
          <p className="font-semibold">Softmax</p>
          <p className="mt-0.5 text-small">
            Turns raw scores into positive weights that add up to 1, so the model can decide how much
            of each word to use.
          </p>
        </div>
        <div className="mt-3 rounded-lg bg-background p-4">
          <p className="font-semibold">Why divide by √d_k?</p>
          <p className="mt-0.5 text-small">
            Very large scores push softmax to its extremes, where the model hardly learns. Dividing
            keeps the scores small.
          </p>
          <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-success-soft px-2.5 py-0.5 text-label text-success">
            <CircleCheck aria-hidden="true" className="size-3.5" strokeWidth={2} />
            From section 3.2.1
          </p>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-small text-secondary">
        Example of a paper open in PaperLens AI
      </figcaption>
    </figure>
  );
}

function Code({ children }: { children: ReactNode }) {
  return <span className="font-mono text-[0.85em]">{children}</span>;
}
