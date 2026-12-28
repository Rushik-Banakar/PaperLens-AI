"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { errorMessage, logOut } from "@/lib/api";
import { isGuest } from "@/lib/demo";
import { useSession } from "./session";
import { Button } from "./ui";

export function SignOutButton() {
  const router = useRouter();
  const { profile } = useSession();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function signOut() {
    setBusy(true);
    setProblem("");
    try {
      await logOut();
      router.replace("/sign-in"); // Leaving the workspace also forgets the loaded profile.
    } catch (error) {
      setProblem(errorMessage(error)); // Still signed in, so say so instead of pretending.
      setBusy(false);
    }
  }

  return (
    <div className="flex items-center gap-3">
      {problem && (
        <span role="alert" className="text-small text-error">
          {problem}
        </span>
      )}
      <Button look="secondary" busy={busy} onClick={signOut} className="whitespace-nowrap">
        {isGuest(profile) ? "Leave" : "Sign out"}
      </Button>
    </div>
  );
}
