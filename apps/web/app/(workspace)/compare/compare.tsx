"use client";

import { Columns3, Trash2, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { Modal } from "@/components/modal";
import { useSession } from "@/components/session";
import { Button, buttonClass, ErrorNote, INPUT } from "@/components/ui";
import {
  deleteComparison,
  type ListedComparison,
  listComparisons,
  listPapers,
  type Paper,
  startComparison,
} from "@/lib/api";
import { MAX_PAPERS, MIN_PAPERS } from "@/lib/comparisons";
import { formatDate, isReadable } from "@/lib/papers";
import { usePolled } from "@/lib/use-polled";

const never = () => false;

export function Compare({ chosen }: { chosen: string }) {
  const load = useCallback(async () => {
    const [papers, comparisons] = await Promise.all([
      listPapers({ limit: 100 }),
      listComparisons(),
    ]);
    return { papers: papers.items.filter(isReadable), comparisons: comparisons.items };
  }, []);
  const { value, problem, reload } = usePolled(load, never);
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-headline">Compare Research Papers</h1>
        <p className="text-secondary">
          See {MIN_PAPERS} to {MAX_PAPERS} of your papers side by side, with links to the passages.
        </p>
      </header>
      <ErrorNote>{problem}</ErrorNote>
      {!value && !problem && <p role="status">Loading your papers</p>}
      {value && (
        <>
          <Picker papers={value.papers} chosen={chosen} />
          <SavedComparisons comparisons={value.comparisons} onDeleted={reload} />
        </>
      )}
    </div>
  );
}

function Picker({ papers, chosen }: { papers: Paper[]; chosen: string }) {
  const router = useRouter();
  const { explainError } = useSession();
  const [ids, setIds] = useState(() =>
    [...new Set(chosen.split(","))]
      .filter((id) => papers.some((paper) => paper.id === id))
      .slice(0, MAX_PAPERS),
  );
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const others = papers.filter(({ id }) => !ids.includes(id));

  if (papers.length < MIN_PAPERS) {
    return (
      <div className="rounded-xl border border-line bg-surface px-6 py-12 text-center">
        <p className="text-title">You need at least two papers that are ready to read</p>
        <p className="mt-2 text-secondary">Add papers to your library, or find new ones.</p>
        <div className="mt-4 flex flex-wrap justify-center gap-3">
          <Link href="/library" className={buttonClass("secondary")}>
            Open library
          </Link>
          <Link href="/discover" className={buttonClass("secondary")}>
            Discover papers
          </Link>
        </div>
      </div>
    );
  }

  async function start() {
    setBusy(true);
    setProblem("");
    try {
      const { id } = await startComparison(ids);
      router.push(`/compare/${id}`);
    } catch (error) {
      setProblem(explainError(error));
      setBusy(false);
    }
  }

  return (
    <section
      aria-labelledby="picker-heading"
      className="flex flex-col gap-4 rounded-xl border border-line bg-surface p-4"
    >
      <h2 id="picker-heading" className="text-small text-secondary">
        Selected papers ({ids.length} of {MAX_PAPERS}, at least {MIN_PAPERS})
      </h2>
      {ids.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {ids.map((id) => {
            const { title } = papers.find((paper) => paper.id === id)!;
            return (
              <li
                key={id}
                className="flex max-w-full items-center gap-2 rounded-md border border-line bg-background px-3 py-2 text-label"
              >
                <span className="min-w-0 break-words">{title}</span>
                <button
                  type="button"
                  aria-label={`Remove ${title}`}
                  disabled={busy}
                  onClick={() => setIds(ids.filter((other) => other !== id))}
                  className="shrink-0 text-secondary hover:text-ink"
                >
                  <X aria-hidden="true" className="size-4" strokeWidth={1.75} />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <ErrorNote>{problem}</ErrorNote>
      <div className="flex flex-wrap gap-3">
        {ids.length < MAX_PAPERS && others.length > 0 && (
          <select
            aria-label="Add a paper from your library"
            value=""
            disabled={busy}
            onChange={(event) => setIds([...ids, event.target.value])}
            className={`${INPUT} min-w-0 sm:!w-96`}
          >
            <option value="">Add a paper from your library</option>
            {others.map(({ id, title }) => (
              <option key={id} value={id}>
                {title}
              </option>
            ))}
          </select>
        )}
        <Button busy={busy} disabled={ids.length < MIN_PAPERS} onClick={start}>
          {!busy && <Columns3 aria-hidden="true" className="size-4" strokeWidth={1.75} />}
          Compare
        </Button>
      </div>
    </section>
  );
}

type SavedComparisonsProps = { comparisons: ListedComparison[]; onDeleted: () => void };

function SavedComparisons({ comparisons, onDeleted }: SavedComparisonsProps) {
  const { explainError } = useSession();
  const [deleting, setDeleting] = useState<ListedComparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  if (comparisons.length === 0) return null;

  async function remove(id: string) {
    setBusy(true);
    setProblem("");
    try {
      await deleteComparison(id);
      setDeleting(null);
      onDeleted();
    } catch (error) {
      setProblem(explainError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="saved-heading" className="rounded-xl border border-line bg-surface">
      <h2 id="saved-heading" className="p-4 text-title">
        Saved comparisons
      </h2>
      <ul className="divide-y divide-line border-t border-line">
        {comparisons.map((comparison) => (
          <li key={comparison.id} className="flex items-center justify-between gap-4 p-4">
            <div className="min-w-0">
              <Link
                href={`/compare/${comparison.id}`}
                className="break-words text-sm font-medium hover:underline"
              >
                {comparison.papers.map(({ title }) => title).join(" · ")}
              </Link>
              <p className="mt-1 text-small text-secondary">
                {formatDate(comparison.created_at)}
                {!comparison.is_written && " · Not finished yet"}
                {comparison.papers.some((paper) => paper.is_deleted) && " · A paper was deleted"}
              </p>
            </div>
            <Button
              look="quiet"
              className="shrink-0 !px-2"
              aria-label={`Delete the comparison of ${comparison.papers.map(({ title }) => title).join(" and ")}`}
              onClick={() => setDeleting(comparison)}
            >
              <Trash2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          </li>
        ))}
      </ul>
      {deleting && (
        <Modal title="Delete this comparison?" busy={busy} onClose={() => setDeleting(null)}>
          <div className="flex flex-col gap-3 px-6 py-4 text-secondary">
            <p>The comparison and its questions will be deleted. Your papers stay.</p>
            <ErrorNote>{problem}</ErrorNote>
          </div>
          <div className="flex justify-end gap-3 border-t border-line px-6 py-4">
            <Button look="secondary" disabled={busy} onClick={() => setDeleting(null)}>
              Cancel
            </Button>
            <Button look="danger" busy={busy} onClick={() => remove(deleting.id)}>
              Delete
            </Button>
          </div>
        </Modal>
      )}
    </section>
  );
}
