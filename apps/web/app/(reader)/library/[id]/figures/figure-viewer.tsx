"use client";

import { Maximize2, Minimize2, ZoomIn, ZoomOut } from "lucide-react";
import { useState } from "react";
import { NORMAL_SIZE, PaperPicture } from "@/components/paper-picture";
import { PdfLink } from "@/components/pdf-link";
import { Button } from "@/components/ui";
import type { Figure } from "@/lib/api";
import { NO_PAGE } from "@/lib/article";
import { captionText, figureName } from "@/lib/figures";

const ZOOMS = [0.5, 0.75, 1, 1.5, 2, 3];

type FigureViewerProps = {
  paperId: string;
  figure: Figure;
  isExpanded: boolean;
  onExpand: (isExpanded: boolean) => void;
};

/** The original picture. Never changed, and without anything drawn on it by the AI. */
export function FigureViewer({ paperId, figure, isExpanded, onExpand }: FigureViewerProps) {
  const [zoom, setZoom] = useState<number | null>(null); // Empty: fits into the frame.
  const { picture, page, section } = figure;
  const smaller = ZOOMS.findLast((step) => step < (zoom ?? 1));
  const larger = ZOOMS.find((step) => step > (zoom ?? 1));

  return (
    <figure className="flex min-h-0 flex-1 flex-col rounded-xl border border-line bg-surface">
      <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
        <span className="rounded border border-line bg-background px-2 py-1 text-label text-secondary">
          From the paper
        </span>
        <PdfLink
          paperId={paperId}
          page={page}
          className="inline-flex items-center gap-1.5 text-small text-secondary hover:text-ink hover:underline"
        >
          {page === NO_PAGE ? "Original PDF" : `Page ${page}`}
        </PdfLink>
        {picture && (
          <span className="ml-auto flex items-center gap-1">
            <Button
              look="quiet"
              className="!px-2"
              aria-label="Smaller"
              disabled={smaller === undefined}
              onClick={() => setZoom(smaller ?? zoom)}
            >
              <ZoomOut aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
            <Button look="quiet" className="!px-2 font-mono !text-label" onClick={() => setZoom(null)}>
              {zoom === null ? "Fits" : `${zoom * 100}%`}
              <span className="sr-only">. Fit to the frame</span>
            </Button>
            <Button
              look="quiet"
              className="!px-2"
              aria-label="Larger"
              disabled={larger === undefined}
              onClick={() => setZoom(larger ?? zoom)}
            >
              <ZoomIn aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
            <Button
              look="secondary"
              className="max-lg:hidden"
              aria-pressed={isExpanded}
              onClick={() => onExpand(!isExpanded)}
            >
              {isExpanded ? (
                <Minimize2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
              ) : (
                <Maximize2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
              )}
              {isExpanded ? "Side by side" : "Expand"}
            </Button>
          </span>
        )}
      </div>
      {/* The keyboard can scroll it, because it can have the focus. */}
      <div
        tabIndex={0}
        role="region"
        aria-label={`Picture of ${figureName(figure)}`}
        className="flex min-h-0 flex-1 overflow-auto p-4"
      >
        {picture ? (
          <PaperPicture
            paperId={paperId}
            position={figure.position}
            alt={figure.caption || figureName(figure)}
            size={picture}
            isLazy={false}
            style={
              zoom === null
                ? { width: picture.width, maxHeight: "100%", objectFit: "contain" }
                : { width: picture.width * NORMAL_SIZE * zoom, maxWidth: "none" }
            }
            className={`m-auto ${zoom === null ? "max-w-full" : "shrink-0"}`}
          />
        ) : (
          <pre className="m-auto font-mono text-small">{figure.text}</pre>
        )}
      </div>
      <figcaption className="max-h-40 overflow-y-auto border-t border-line p-4 font-serif">
        <span className="font-semibold">{figureName(figure)}</span>
        {figure.caption && <> · {captionText(figure)}</>}
        {section && <span className="mt-1 block font-sans text-label text-secondary">{section}</span>}
      </figcaption>
    </figure>
  );
}
