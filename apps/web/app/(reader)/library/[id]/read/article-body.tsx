"use client";

import { Bookmark, ScanEye, Sigma } from "lucide-react";
import Link from "next/link";
import { Formula } from "@/components/math";
import { PaperPicture } from "@/components/paper-picture";
import { PdfLink } from "@/components/pdf-link";
import { buttonClass } from "@/components/ui";
import type { ArticleBlock, Note, TermMark } from "@/lib/api";
import {
  groupLists,
  type Mark,
  markText,
  NO_PAGE,
  pageSuffix,
  parseTable,
  type Place,
} from "@/lib/article";
import { equationName, hasExactFormula } from "@/lib/equations";
import { figureHash } from "@/lib/figures";

export const blockId = (position: number) => `block-${position}`;

type ArticleBodyProps = {
  paperId: string;
  blocks: ArticleBlock[];
  notes: Note[];
  terms: TermMark[];
  places: Map<string, Place | null>;
  selectedId: string | null;
  onOpenNote: (id: string) => void;
  onBookmark: (position: number) => void;
  /** The equation that is open in the equation explorer. */
  openEquation: number | null;
  onExplainEquation: (block: ArticleBlock) => void;
};

export function ArticleBody(props: ArticleBodyProps) {
  const { paperId, blocks, notes, terms, places, selectedId, onOpenNote, onBookmark } = props;
  const marks = new Map<number, Mark[]>();
  const bookmarks = new Map<number, string>();
  for (const note of notes) {
    const place = places.get(note.id);
    if (!place) continue;
    if (note.kind === "bookmark") bookmarks.set(place.position, note.id);
    else marks.set(place.position, [...(marks.get(place.position) ?? []), { noteId: note.id, ...place }]);
  }

  const termsAt = Map.groupBy(terms, ({ position }) => position);

  const text = (block: ArticleBlock) => (
    <MarkedText
      block={block}
      marks={marks.get(block.position) ?? []}
      terms={termsAt.get(block.position) ?? []}
      selectedId={selectedId}
      onOpenNote={onOpenNote}
    />
  );

  return (
    <div className="font-serif text-lg leading-[1.7]">
      {groupLists(blocks).map((group) => {
        const [block] = group;
        const place = { id: blockId(block.position), "data-block": block.position };
        switch (block.kind) {
          case "list_item":
            return (
              <ul key={block.position} className="my-5 flex flex-col gap-2 pl-5">
                {group.map((item) => (
                  <li
                    key={item.position}
                    id={blockId(item.position)}
                    data-block={item.position}
                    className={`scroll-mt-20 break-words ${isNumbered(item) ? "" : "list-disc"}`}
                  >
                    {text(item)}
                  </li>
                ))}
              </ul>
            );
          case "heading": {
            const Heading = (block.level ?? 1) > 1 ? "h3" : "h2";
            const bookmark = bookmarks.get(block.position);
            return (
              <div key={block.position} {...place} className="mb-3 mt-10 flex scroll-mt-20 items-start gap-2">
                <Heading
                  className={`min-w-0 break-words font-semibold ${
                    Heading === "h2" ? "text-[22px] leading-8" : "text-lg leading-7"
                  }`}
                >
                  {text(block)}
                </Heading>
                <button
                  type="button"
                  aria-label={bookmark ? "Open this bookmark" : "Bookmark this section"}
                  title={bookmark ? "Open this bookmark" : "Bookmark this section"}
                  onClick={() => (bookmark ? onOpenNote(bookmark) : onBookmark(block.position))}
                  className="rounded p-1.5 text-secondary hover:bg-background hover:text-ink"
                >
                  <Bookmark
                    aria-hidden="true"
                    className={`size-4 ${bookmark ? "fill-accent text-accent" : ""}`}
                    strokeWidth={1.75}
                  />
                </button>
              </div>
            );
          }
          case "equation":
            return (
              <Equation
                key={block.position}
                block={block}
                paperId={paperId}
                isOpen={block.position === props.openEquation}
                onExplain={() => props.onExplainEquation(block)}
              />
            );
          case "table":
          case "figure":
            return <Figure key={block.position} block={block} paperId={paperId} hasExplorer />;
          case "code":
            return (
              <pre
                key={block.position}
                {...place}
                className="my-6 scroll-mt-20 overflow-x-auto rounded-lg border border-line bg-background p-4 font-mono text-small"
              >
                {text(block)}
              </pre>
            );
          case "footnote":
            return (
              <p
                key={block.position}
                {...place}
                className="my-3 scroll-mt-20 break-words border-l-2 border-line pl-3 font-sans text-small text-secondary"
              >
                {text(block)}
              </p>
            );
          default:
            return (
              <p key={block.position} {...place} className="my-5 scroll-mt-20 break-words">
                {text(block)}
              </p>
            );
        }
      })}
    </div>
  );
}

/** Authors, addresses and notices from the first page, kept small. */
export function FrontMatter({ blocks, paperId }: { blocks: ArticleBlock[]; paperId: string }) {
  if (blocks.length === 0) return null;
  return (
    <details className="mt-4 text-small text-secondary">
      <summary className="cursor-pointer hover:text-ink">Authors and notices</summary>
      {blocks.map((block) =>
        block.picture ? (
          <Figure key={block.position} block={block} paperId={paperId} />
        ) : (
          <p key={block.position} className="mt-2 break-words">
            {block.text}
          </p>
        ),
      )}
    </details>
  );
}

function isNumbered(block: ArticleBlock): boolean {
  return /^[[(]?\w{1,3}[\]).]\s/.test(block.text);
}

type MarkedTextProps = {
  block: ArticleBlock;
  marks: Mark[];
  terms: TermMark[];
  selectedId: string | null;
  onOpenNote: (id: string) => void;
};

/** "data-text" must contain exactly the block's text: selections are measured in it. */
function MarkedText({ block, marks, terms, selectedId, onOpenNote }: MarkedTextProps) {
  return (
    <span data-text={block.position}>
      {markText(block.text, marks, terms).map(({ text, noteId, term }, index) =>
        term !== null ? (
          // useTermHover opens these.
          <span
            key={index}
            data-term={term}
            role="button"
            aria-haspopup="dialog"
            tabIndex={0}
            className={`cursor-help rounded-sm underline decoration-line-strong decoration-dotted decoration-2 underline-offset-4 hover:bg-highlight hover:decoration-accent ${
              noteId === null ? "" : "bg-highlight"
            }`}
          >
            {text}
          </span>
        ) : noteId === null ? (
          text
        ) : (
          <mark
            key={index}
            role="button"
            tabIndex={0}
            onClick={() => onOpenNote(noteId)}
            onKeyDown={(event) => {
              if (event.key === "Enter") onOpenNote(noteId);
            }}
            className={`cursor-pointer rounded-sm bg-highlight text-ink ${
              noteId === selectedId ? "outline outline-2 outline-accent" : "hover:bg-line"
            }`}
          >
            {text}
          </mark>
        ),
      )}
    </span>
  );
}

type EquationProps = {
  block: ArticleBlock;
  paperId: string;
  isOpen: boolean;
  onExplain: () => void;
};

function Equation({ block, paperId, isOpen, onExplain }: EquationProps) {
  return (
    <figure
      id={blockId(block.position)}
      data-block={block.position}
      className={`my-8 scroll-mt-20 rounded-lg border p-3 font-sans ${
        isOpen ? "border-accent bg-highlight" : "border-transparent"
      }`}
    >
      {block.picture ? (
        <div className="overflow-x-auto formula-picture">
          <Picture block={block} paperId={paperId} size={block.picture} />
        </div>
      ) : (
        <EquationText block={block} />
      )}
      <figcaption className="mt-2 flex justify-end">
        <button
          type="button"
          aria-label={`Explain ${equationName(block)}${pageSuffix(block.page)}`}
          aria-pressed={isOpen}
          onClick={onExplain}
          className={buttonClass("quiet", "!gap-1.5 !px-2 !py-1 !text-label")}
        >
          <Sigma aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
          {isOpen ? "Open in Equation Explorer" : "Explain this equation"}
        </button>
      </figcaption>
    </figure>
  );
}

/** For an equation without a picture. */
export function EquationText({ block }: { block: ArticleBlock }) {
  if (!hasExactFormula(block)) return <p className="break-words font-mono text-small">{block.text}</p>;
  return (
    <div className="overflow-x-auto overflow-y-hidden py-1">
      <Formula latex={block.text} display />
    </div>
  );
}

type FigureProps = {
  block: ArticleBlock;
  paperId: string;
  /** False for pictures from the title page, such as logos. */
  hasExplorer?: boolean;
};

function Figure({ block, paperId, hasExplorer = false }: FigureProps) {
  const rows = block.kind === "table" ? parseTable(block.text) : [];
  const isTable = rows.length > 0;
  return (
    <figure
      id={blockId(block.position)}
      data-block={block.position}
      className={`my-8 scroll-mt-20 font-sans ${
        block.kind === "equation" ? "" : "rounded-lg border border-line p-4"
      }`}
    >
      {block.picture ? (
        <div className="overflow-x-auto">
          <Picture block={block} paperId={paperId} size={block.picture} />
        </div>
      ) : isTable ? (
        <TextTable rows={rows} />
      ) : block.text ? (
        <p className="break-words font-mono text-small">{block.text}</p>
      ) : (
        <p className="text-small text-secondary">This picture is only in the original PDF.</p>
      )}
      {(block.caption || block.kind !== "equation") && (
        <figcaption className="mt-4 text-small text-secondary">
          {block.caption}
          <span className="mt-2 flex flex-wrap items-center gap-4">
            <PdfLink
              paperId={paperId}
              page={block.page}
              className="inline-flex items-center gap-1.5 hover:text-ink hover:underline"
            >
              {block.page === NO_PAGE ? "Original PDF" : `Page ${block.page}`}
            </PdfLink>
            {hasExplorer && (block.picture || block.text) && (
              <Link
                href={`/library/${paperId}/figures${figureHash(block.position)}`}
                className="inline-flex items-center gap-1.5 hover:text-ink hover:underline"
              >
                <ScanEye aria-hidden="true" className="size-4" strokeWidth={1.75} />
                Open in Figure Explorer
              </Link>
            )}
          </span>
        </figcaption>
      )}
      {block.picture && isTable && (
        <details className="mt-2 text-small text-secondary">
          <summary className="cursor-pointer hover:text-ink">Show as text</summary>
          <div className="mt-3">
            <TextTable rows={rows} />
          </div>
        </details>
      )}
    </figure>
  );
}

type PictureProps = {
  block: ArticleBlock;
  paperId: string;
  size: { width: number; height: number };
};

function Picture({ block, paperId, size }: PictureProps) {
  return (
    <PaperPicture
      paperId={paperId}
      position={block.position}
      alt={block.caption || block.text || `Figure${pageSuffix(block.page)}`}
      size={size}
      // On phones a table keeps its size and scrolls, because small numbers are unreadable.
      className={`mx-auto ${block.kind === "table" ? "max-w-none sm:max-w-full" : "max-w-full"}`}
    />
  );
}

function TextTable({ rows: [head, ...rows] }: { rows: string[][] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-small text-ink">
        <thead>
          <tr>
            {head.map((cell, index) => (
              <th key={index} scope="col" className="border-b border-line-strong px-2 py-1.5 font-semibold">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, index) => (
                <td key={index} className="border-b border-line px-2 py-1.5">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
