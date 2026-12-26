/** Texts about notes, shared by the reader and "My Notes". */

import type { NoteKind } from "./api";

export const NOTE_LABELS: Record<NoteKind, string> = {
  highlight: "Highlight",
  bookmark: "Bookmark",
  note: "Personal Note",
};
