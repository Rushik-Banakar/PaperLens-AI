import type { Metadata } from "next";
import { FiguresPage } from "./figures";

export const metadata: Metadata = { title: "Figure Explorer" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <FiguresPage id={id} />;
}
