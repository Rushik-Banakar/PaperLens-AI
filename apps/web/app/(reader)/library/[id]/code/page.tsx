import type { Metadata } from "next";
import { CodePage } from "./workspace";

export const metadata: Metadata = { title: "Research-to-Code" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <CodePage id={id} />;
}
