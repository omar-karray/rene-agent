"use client";

import { useState } from "react";
import { setLocale, useLocale } from "@/components/locale";
import { LanguageSwitch } from "@/components/kit/auth/language-switch";
import { mockSignIn } from "@/components/kit/auth/mock";
import { SignInScreen, type SignInAccount } from "@/components/kit/auth/sign-in";
import type { SignInView } from "@/components/kit/auth/states";
import { BRAND } from "@/lib/brand";
import { DICTIONARIES, LOCALES, parseLocale } from "@/lib/i18n/locale";

/*
 * René's sign-in: the auth kit's screen with René's name, its line, the fiction notice and the product's words
 * (French by default, English through the switch, lib/i18n). UI only: the form answers through the kit's mock; the
 * gate (Authelia) plugs in later, with no change to the screen (see the journal row of the auth screen).
 */

/** An invented account, for the « access denied » view. */
const DEMO_ACCOUNT: SignInAccount = { name: "Lou Bernard", id: "lou.bernard@cadenza.example" };
/** The fields as the PO left them, for the views that show a try (error, locked, loading). */
const DEMO_FIELDS = { username: "lou.bernard", password: "not-a-real-password" };

export function ReneSignIn({ view, returnTo }: { view: SignInView; returnTo: string | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [submit] = useState(() => mockSignIn());
  const tried = view === "error" || view === "locked" || view === "loading";
  const languages = LOCALES.map((code) => ({ code, short: code.toUpperCase(), name: t.shell.languages[code] }));
  return (
    <SignInScreen
      brand={{ name: BRAND.name, tagline: t.auth.tagline, notice: t.auth.fiction }}
      words={t.auth.signIn}
      view={view}
      returnTo={returnTo}
      account={view === "denied" ? DEMO_ACCOUNT : null}
      initial={tried ? DEMO_FIELDS : undefined}
      onSubmit={submit}
      signOutHref="/connexion?state=signed-out"
      aside={<LanguageSwitch options={languages} current={locale} onChange={(code) => setLocale(parseLocale(code))} label={t.shell.language} />}
    />
  );
}
