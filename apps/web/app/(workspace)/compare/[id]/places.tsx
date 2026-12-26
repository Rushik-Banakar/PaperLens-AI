import Link from "next/link";
import type { ComparedPaper, PaperPlace } from "@/lib/api";
import { describePlace } from "@/lib/chat";
import { nameOf, placeLink } from "@/lib/comparisons";

type PlacesProps = {
  places: PaperPlace[];
  papers: ComparedPaper[];
  /** False where it is already clear which paper is meant. */
  showNames?: boolean;
};

/** Links to the passages behind a statement. Without a link if the paper was deleted. */
export function Places({ places, papers, showNames = true }: PlacesProps) {
  if (places.length === 0) return null;
  return (
    <p className="flex flex-wrap gap-x-3 gap-y-1 text-label text-secondary">
      {places.map((place) => {
        const link = placeLink(papers, place);
        const text = `${showNames ? `${nameOf(papers, place.paper)}, ` : ""}${describePlace(place)}`;
        const key = `${place.paper}-${place.position}`;
        return link ? (
          <Link
            key={key}
            href={link}
            title={place.section}
            className="break-words font-mono underline hover:text-ink"
          >
            {text}
          </Link>
        ) : (
          <span key={key} title="This paper was deleted" className="break-words font-mono line-through">
            {text}
          </span>
        );
      })}
    </p>
  );
}
