import { BookMarked, CircleCheck, PanelLeft, PanelRight } from "lucide-react";
import type { ReactNode } from "react";

/** A still example of the reader for the landing page. The paper text is paraphrased. */
export function ReaderPreview() {
  return (
    <figure className="mt-12 w-full">
      <div className="overflow-hidden rounded-lg border border-line bg-surface">
        <div className="flex items-center justify-between gap-4 border-b border-line bg-background px-4 py-3 text-label">
          <div className="flex min-w-0 items-center gap-3">
            <PanelLeft aria-hidden="true" className="size-4 shrink-0 text-secondary" strokeWidth={1.75} />
            <span className="truncate">
              <span className="text-secondary">Library / </span>Attention Is All You Need
            </span>
            <span className="hidden rounded border border-line bg-surface px-2 py-1 font-mono text-secondary sm:inline">
              arXiv:1706.03762
            </span>
          </div>
          <PanelRight aria-hidden="true" className="size-4 shrink-0 text-secondary" strokeWidth={1.75} />
        </div>

        <div className="grid lg:grid-cols-12">
          <div className="flex flex-col gap-6 p-6 md:p-8 lg:col-span-7">
            <div className="border-b border-line pb-4">
              <p className="text-label text-secondary">Section 3.2 · Attention</p>
              <p className="mt-2 font-serif text-[22px] font-semibold leading-[30px]">
                3.2.1 Scaled Dot-Product Attention
              </p>
            </div>
            <p className="font-serif text-lg leading-[30px]">
              Each query is compared with every key using a dot product. The scores are divided by{" "}
              <Code>√d_k</Code>, and a <Term>softmax function</Term> turns them into weights for the
              values.
            </p>
            <div className="flex items-center justify-between gap-4 overflow-x-auto rounded-lg border border-line bg-background p-4 font-mono">
              <span className="flex-1 text-center">
                Attention(Q, K, V) = softmax((Q Kᵀ) / √d_k) V
              </span>
              <span className="text-xs text-secondary">(1)</span>
            </div>
            <div className="max-w-md rounded-lg border border-line p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-2 text-title">
                  <BookMarked aria-hidden="true" className="size-4 text-accent" strokeWidth={1.75} />
                  Softmax Function
                </span>
                <span className="rounded bg-highlight px-2 py-1 text-label">Concept</span>
              </div>
              <p className="mt-2 text-small">
                Turns raw attention scores into positive weights that add up to 1. Very large scores
                push it into a flat region where gradients almost disappear.
              </p>
            </div>
          </div>

          <div className="flex flex-col gap-4 border-t border-line bg-background p-6 lg:col-span-5 lg:border-l lg:border-t-0">
            <div className="rounded-lg border border-line bg-surface p-4">
              <p className="text-label text-secondary">You</p>
              <p className="mt-2">Why divide by √d_k before applying softmax?</p>
            </div>
            <div className="rounded-lg border border-line bg-surface p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-label text-accent">PaperLens Assistant</span>
                <span className="rounded border border-line bg-background px-2 py-1 font-mono text-xs text-secondary">
                  §3.2.1 · Eq. (1)
                </span>
              </div>
              <p className="mt-3 text-small">
                If the parts of the query and key are independent with mean 0 and variance 1, their
                dot product has variance <Code>d_k</Code>. Dividing by <Code>√d_k</Code> brings the
                variance back to 1, so softmax keeps useful gradients.
              </p>
              <p className="mt-3 flex items-center gap-2 border-t border-line pt-3 text-label text-secondary">
                <CircleCheck aria-hidden="true" className="size-4 text-success" strokeWidth={1.75} />
                Grounded in Section 3.2.1
              </p>
            </div>
          </div>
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

function Term({ children }: { children: ReactNode }) {
  return <span className="rounded border-b border-accent bg-highlight px-1">{children}</span>;
}
