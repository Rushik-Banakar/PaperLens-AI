import type { Metadata } from "next";
import { KnowledgeGraph } from "./knowledge-graph";

export const metadata: Metadata = { title: "Knowledge Graph" };

/** "/graph?concept=softmax" opens the page with this concept. */
export default async function Page({ searchParams }: PageProps<"/graph">) {
  const { concept } = await searchParams;
  return <KnowledgeGraph startWith={typeof concept === "string" ? concept : null} />;
}
