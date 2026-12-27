"use client";

import { useRouter } from "next/navigation";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { errorMessage, getProfile, isSignedOut, type Profile } from "@/lib/api";
import { DEMO, waitUntilAwake } from "@/lib/demo";
import { Button, ErrorNote, PageLoading } from "./ui";

type Session = {
  profile: Profile;
  setProfile: (profile: Profile) => void;
  /** Returns a message to show. If the session has ended, also opens the sign-in page. */
  explainError: (error: unknown) => string;
};

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession must be used inside SessionProvider");
  return session;
}

/**
 * Shows its pages only to signed-in users. This is for convenience, not security:
 * the API checks every request itself.
 */
export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [problem, setProblem] = useState("");
  const [isWaking, setIsWaking] = useState(false);

  const explainError = useCallback(
    (error: unknown) => {
      if (isSignedOut(error)) router.replace("/sign-in");
      return errorMessage(error);
    },
    [router],
  );

  const load = useCallback(async () => {
    setProblem("");
    try {
      setProfile(await getProfile().catch(wakeAndTryAgain));
    } catch (error) {
      if (isSignedOut(error)) router.replace("/sign-in");
      else setProblem(errorMessage(error));
    } finally {
      setIsWaking(false);
    }

    /** The demo's free server may be asleep. Anything else is a real problem. */
    async function wakeAndTryAgain(error: unknown) {
      if (!DEMO || isSignedOut(error)) throw error;
      setIsWaking(true);
      if (!(await waitUntilAwake())) throw error;
      return getProfile();
    }
  }, [router]);

  useEffect(() => {
    void load();
  }, [load]);

  if (problem) {
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 px-6">
        <ErrorNote>{problem}</ErrorNote>
        <Button look="secondary" onClick={load}>
          Try again
        </Button>
      </main>
    );
  }
  if (isWaking) {
    return (
      <main className="flex min-h-screen items-center justify-center px-6 text-center">
        <p role="status">Starting the free server. This can take half a minute.</p>
      </main>
    );
  }
  if (!profile) return <PageLoading />;
  return <SessionContext value={{ profile, setProfile, explainError }}>{children}</SessionContext>;
}
