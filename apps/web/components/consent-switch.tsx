"use client";

import { AI_CONSENT } from "@/lib/profile-options";
import { Switch } from "./switch";

type ConsentSwitchProps = { checked: boolean; onChange: (checked: boolean) => void };

/** Permission to send paper excerpts to an outside AI provider. Off unless the user turns it on. */
export function ConsentSwitch(props: ConsentSwitchProps) {
  return (
    <Switch id="consent" label={AI_CONSENT.label} {...props}>
      {AI_CONSENT.description} {AI_CONSENT.details}
    </Switch>
  );
}
