"use client";

import { FileText } from "lucide-react";
import type { MouseEvent, ReactNode } from "react";
import { getProfile } from "@/lib/api";
import { useSession } from "./session";

type PdfLinkProps = { paperId: string; page?: number; className?: string; children: ReactNode };

/** Opens the original PDF in a new tab, at a page if one is given. */
export function PdfLink({ paperId, page, className, children }: PdfLinkProps) {
  const { explainError } = useSession();
  const address = `/api/v1/papers/${paperId}/pdf${page ? `#page=${page}` : ""}`;

  async function open(event: MouseEvent) {
    event.preventDefault();
    // Browsers only allow a new tab directly after a click, so open it before waiting.
    const tab = window.open("about:blank", "_blank");
    try {
      await getProfile(); // Renews an expired session, which a plain link cannot do.
      if (tab) tab.location.replace(address);
      else window.location.assign(address);
    } catch (error) {
      tab?.close();
      explainError(error);
    }
  }

  return (
    <a href={address} target="_blank" rel="noreferrer" onClick={open} className={className}>
      <FileText aria-hidden="true" className="size-4 shrink-0" strokeWidth={1.75} />
      {children}
    </a>
  );
}
