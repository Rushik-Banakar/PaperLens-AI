"use client";

import { AuthCard } from "@/components/auth-card";
import { PasswordField } from "@/components/password-field";
import { Field } from "@/components/ui";
import { logIn } from "@/lib/api";

export function SignInForm() {
  return (
    <AuthCard
      title="Welcome back"
      subtitle="Continue your research journey."
      submitLabel="Sign In"
      onSubmit={(form) =>
        logIn({ email: String(form.get("email")), password: String(form.get("password")) })
      }
      other={{ question: "Don't have an account?", label: "Create an account", href: "/sign-up" }}
    >
      <Field
        id="email"
        name="email"
        type="email"
        label="Email address"
        placeholder="name@institution.edu"
        autoComplete="email"
        required
      />
      <PasswordField
        id="password"
        name="password"
        label="Password"
        placeholder="Enter your password"
        autoComplete="current-password"
        maxLength={128}
        required
      />
    </AuthCard>
  );
}
