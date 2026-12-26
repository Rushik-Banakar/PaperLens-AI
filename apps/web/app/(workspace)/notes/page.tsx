import type { Metadata } from "next";
import { NotesView } from "./notes";

export const metadata: Metadata = { title: "My Notes" };

export default function NotesPage() {
  return <NotesView />;
}
