import type { Metadata } from "next";
import { SummaryView } from "./summary";

export const metadata: Metadata = { title: "Summary" };

export default async function SummaryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SummaryView id={id} />;
}
