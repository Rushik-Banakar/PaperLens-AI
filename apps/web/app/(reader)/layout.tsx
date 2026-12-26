import type { ReactNode } from "react";
import { SessionProvider } from "@/components/session";

/** The reader has its own side panels, so it does not use the workspace menu. */
export default function ReaderLayout({ children }: { children: ReactNode }) {
  return <SessionProvider>{children}</SessionProvider>;
}
