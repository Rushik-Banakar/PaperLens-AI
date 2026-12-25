import type { Metadata } from "next";
import { LibraryView } from "./library";

export const metadata: Metadata = { title: "Research Library" };

export default function LibraryPage() {
  return <LibraryView />;
}
