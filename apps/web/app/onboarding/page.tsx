import type { Metadata } from "next";
import { SessionProvider } from "@/components/session";
import { Onboarding } from "./onboarding";

export const metadata: Metadata = { title: "Set up your workspace" };

export default function OnboardingPage() {
  return (
    <SessionProvider>
      <Onboarding />
    </SessionProvider>
  );
}
