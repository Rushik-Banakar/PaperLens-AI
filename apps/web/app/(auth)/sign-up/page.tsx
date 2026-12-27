import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { DEMO } from "@/lib/demo";
import { SignUpForm } from "./form";

export const metadata: Metadata = { title: "Create Account" };

export default function SignUpPage() {
  if (DEMO) redirect("/"); // The demo has no accounts.
  return <SignUpForm />;
}
