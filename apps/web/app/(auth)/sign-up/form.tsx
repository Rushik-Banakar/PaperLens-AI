"use client";

import { AuthCard } from "@/components/auth-card";
import { PasswordField } from "@/components/password-field";
import { Field } from "@/components/ui";
import { ApiError, register } from "@/lib/api";
import { DEMO } from "@/lib/demo";

function createAccount(form: FormData) {
  const password = String(form.get("password"));
  if (password !== form.get("confirm-password")) {
    throw new ApiError(0, "PASSWORDS_DIFFER", "The two passwords are not the same.");
  }
  return register({
    display_name: String(form.get("name")),
    email: String(form.get("email")),
    password,
  });
}

export function SignUpForm() {
  return (
    <AuthCard
      title="Start your research journey"
      subtitle="Create an account to organize papers, equations, and notes."
      submitLabel="Create Account"
      onSubmit={async (form) => createAccount(form)}
      other={{ question: "Already have an account?", label: "Sign In", href: "/sign-in" }}
    >
      <Field
        id="name"
        name="name"
        label="Full name"
        placeholder="Dr. Elena Vance"
        autoComplete="name"
        maxLength={80}
        required
      />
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
        placeholder="Create a password"
        hint="At least 10 characters. A few unrelated words work well."
        autoComplete="new-password"
        minLength={10}
        maxLength={128}
        required
      />
      <PasswordField
        id="confirm-password"
        name="confirm-password"
        label="Confirm password"
        placeholder="Re-enter your password"
        autoComplete="new-password"
        maxLength={128}
        required
      />
      {DEMO && (
        <p className="text-small text-secondary">
          We save your name, email address and what you do here, and only a protected form of your
          password. There is no way to reset a forgotten password yet. You can delete your account at
          any time in Settings.
        </p>
      )}
    </AuthCard>
  );
}
