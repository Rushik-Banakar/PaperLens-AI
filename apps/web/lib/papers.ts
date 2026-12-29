/** Small rules and texts about papers, shared by several screens. */

import type { Paper, PaperStatus } from "./api";

export const MAX_FILE_BYTES = 25 * 1024 * 1024;

export const STATUS_LABELS: Record<PaperStatus, string> = {
  queued: "Waiting",
  processing: "Processing",
  ready: "Ready",
  partial: "Partially Available",
  failed: "Failed",
  canceled: "Canceled",
};

export function isBusy(paper: Paper): boolean {
  return paper.status === "queued" || paper.status === "processing";
}

export function isReadable(paper: Paper): boolean {
  return paper.status === "ready" || paper.status === "partial";
}

/** Read from arXiv's web page and not from a PDF, so it has no pages. */
export function isWebVersion(paper: Paper): boolean {
  return paper.status === "ready" && paper.page_count === null;
}

/** Shown after adding a paper online. Measured there: 21 seconds, and 2.5 minutes for 75 pages. */
export const PREPARING_NOTE =
  "You can read it now. AI questions are ready in about half a minute, or a few minutes for a very long paper.";

const PREPARING_MS = 5 * 60 * 1000;

/** Whether the search for AI questions may still be prepared. */
export function isJustAdded(paper: Paper, now = Date.now()): boolean {
  return isWebVersion(paper) && now - Date.parse(paper.created_at) < PREPARING_MS;
}

/** The article if it can be read, or else the page that shows its processing. */
export function paperLink(paper: Paper): string {
  return `/library/${paper.id}${isReadable(paper) ? "/read" : ""}`;
}

/** Why this file cannot be uploaded, or an empty string if it looks fine. */
export function findFileProblem(file: { name: string; size: number }): string {
  if (!file.name.toLowerCase().endsWith(".pdf")) return "Please choose a PDF file.";
  if (file.size > MAX_FILE_BYTES) return "This PDF is larger than 25 MB.";
  if (file.size === 0) return "This file is empty.";
  return "";
}

export function formatSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("en", { dateStyle: "medium" });
}

/** "Ashish Vaswani, Noam Shazeer, Niki Parmar et al. · arXiv:1706.03762" */
export function describeSource(paper: Pick<Paper, "authors" | "arxiv_id" | "file_name">): string {
  const authors = paper.authors.slice(0, 3).join(", ") + (paper.authors.length > 3 ? " et al." : "");
  const source = paper.arxiv_id ? `arXiv:${paper.arxiv_id}` : paper.file_name;
  return authors ? `${authors} · ${source}` : source;
}
