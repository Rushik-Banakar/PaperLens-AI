import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { DEMO } from "@/lib/demo";
import { SignInForm } from "./form";

export const metadata: Metadata = { title: "Sign In" };

export default function SignInPage() {
  if (DEMO) redirect("/"); // The demo has no accounts.
  return <SignInForm />;
}
