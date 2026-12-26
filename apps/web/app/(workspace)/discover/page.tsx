import type { Metadata } from "next";
import { Discover } from "./discover";

export const metadata: Metadata = { title: "Discover Papers" };

type PageProps = { searchParams: Promise<{ paper?: string | string[] }> };

/** "/discover?paper=ID" shows papers around one from the library. */
export default async function Page({ searchParams }: PageProps) {
  const { paper } = await searchParams;
  const paperId = typeof paper === "string" ? paper : undefined;
  return <Discover key={paperId} paperId={paperId} />;
}
