import type { Metadata } from "next";
import { Compare } from "./compare";

export const metadata: Metadata = { title: "Compare Papers" };

type PageProps = { searchParams: Promise<{ papers?: string | string[] }> };

/** "/compare?papers=ID,ID" opens the page with these papers already chosen. */
export default async function Page({ searchParams }: PageProps) {
  const { papers } = await searchParams;
  const chosen = typeof papers === "string" ? papers : "";
  return <Compare key={chosen} chosen={chosen} />;
}
