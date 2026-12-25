"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { Logo } from "@/components/ui";
import { getProfile } from "@/lib/api";

/** The centered card used by sign in and sign up. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  const router = useRouter();

  // Someone who is already signed in does not need these pages.
  useEffect(() => {
    getProfile().then(
      () => router.replace("/dashboard"),
      () => {}, // Not signed in: stay here.
    );
  }, [router]);

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 px-4 py-12">
      <Link href="/" className="rounded-md">
        <Logo />
      </Link>
      {children}
    </main>
  );
}
