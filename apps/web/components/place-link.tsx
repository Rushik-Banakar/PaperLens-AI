import Link from "next/link";
import type { EquationPlace } from "@/lib/api";
import { describePlace } from "@/lib/chat";

/** Opens the reader at a place in the paper. */
export function PlaceLink({ paperId, place }: { paperId: string; place: EquationPlace }) {
  return (
    <Link
      href={`/library/${paperId}/read#block-${place.position}`}
      className="text-label text-accent underline hover:text-ink"
    >
      {describePlace(place)}
    </Link>
  );
}
