import type { Metadata } from "next";
import { ReaderPage } from "./reader";

export const metadata: Metadata = { title: "Reader" };

export default async function ReadPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ReaderPage id={id} />;
}
