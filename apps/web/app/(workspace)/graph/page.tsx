import type { Metadata } from "next";
import { KnowledgeGraph } from "./knowledge-graph";

export const metadata: Metadata = { title: "Knowledge Graph" };

export default function Page() {
  return <KnowledgeGraph />;
}
