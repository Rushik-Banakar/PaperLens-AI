"use client";

import { type CSSProperties, useState } from "react";
import { getProfile } from "@/lib/api";

type PaperPictureProps = {
  paperId: string;
  position: number;
  alt: string;
  size: { width: number; height: number };
  style?: CSSProperties;
  className?: string;
  /** Load it only when it comes near the screen. Good for a long article. */
  isLazy?: boolean;
};

/** The pictures have 200 dots per inch. This shows them slightly larger than on paper. */
export const NORMAL_SIZE = 0.6;

/** A figure, table or equation as it looks in the PDF. */
export function PaperPicture(props: PaperPictureProps) {
  const { paperId, position, alt, size, style, className, isLazy = true } = props;
  const [attempt, setAttempt] = useState(0);

  async function retry() {
    if (attempt > 0) return;
    // Pictures cannot renew an expired session themselves, so do it here and load again.
    await getProfile().catch(() => {});
    setAttempt(1);
  }

  return (
    <img
      src={`/api/v1/papers/${paperId}/pictures/${position}${attempt ? "?again" : ""}`}
      alt={alt}
      width={size.width}
      height={size.height}
      loading={isLazy ? "lazy" : "eager"}
      onError={retry}
      style={{ width: size.width * NORMAL_SIZE, ...style }}
      className={`h-auto ${className ?? ""}`}
    />
  );
}
