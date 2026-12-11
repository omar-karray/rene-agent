"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";
import { setLocale, useLocale } from "@/components/locale";
import { LanguageSwitch } from "@/components/kit/auth/language-switch";
import { mockSignIn } from "@/components/kit/auth/mock";
import { SignInScreen, type SignInAccount } from "@/components/kit/auth/sign-in";
import type { SignInView } from "@/components/kit/auth/states";
import { SIGNED_OUT_HREF } from "@/lib/account";
import { BRAND } from "@/lib/brand";
import { DICTIONARIES, LOCALES, parseLocale } from "@/lib/i18n/locale";

/*
 * René's sign-in: the auth kit's screen with René's name, its mark (the Sparkles of René's chips) and its line, both
 * in René's violet (the screen's two violet touches, René's identity only), the fiction notice and the product's words (French
 * by default, English through the switch, lib/i18n). UI only: the form answers through the kit's mock, which lets
 * the demo password in (`DEMO_PASSWORD`, any username) and goes where the person was going, else home; three wrong
 * tries lock it until a reload. The gate (Authelia, later SSO) plugs in in place of the mock, with no change to the
 * screen (see the journal row of the auth screen).
 */

/** An invented account, for the « access denied » view. */
const DEMO_ACCOUNT: SignInAccount = { name: "Lou Bernard", id: "lou.bernard@cadenza.example" };
/** The fields as the PO left them, for the views that show a try (error, locked, loading). */
const DEMO_FIELDS = { username: "lou.bernard", password: "not-a-real-password" };
/** The mock's one accepted password (UI only: nothing is checked against a user, nothing is kept). */
const DEMO_PASSWORD = "demo";

export function ReneSignIn({ view, returnTo }: { view: SignInView; returnTo: string | null }) {
  const locale = useLocale();
  const router = useRouter();
  const t = DICTIONARIES[locale];
  const [submit] = useState(() => mockSignIn({ accepts: ({ password }) => password === DEMO_PASSWORD }));
  const tried = view === "error" || view === "locked" || view === "loading";
  const languages = LOCALES.map((code) => ({ code, short: code.toUpperCase(), name: t.shell.languages[code] }));
  return (
    <SignInScreen
      brand={{
        name: BRAND.name,
        mark: <Sparkles className="size-7 shrink-0 text-ai" strokeWidth={1.75} aria-hidden data-rene-mark />,
        tagline: t.auth.tagline,
        taglineClassName: "text-ai",
        notice: t.auth.fiction,
      }}
      words={t.auth.signIn}
      view={view}
      returnTo={returnTo}
      account={view === "denied" ? DEMO_ACCOUNT : null}
      initial={tried ? DEMO_FIELDS : undefined}
      onSubmit={submit}
      onSignedIn={(to) => router.replace(to ?? "/")}
      signOutHref={SIGNED_OUT_HREF}
      aside={<LanguageSwitch options={languages} current={locale} onChange={(code) => setLocale(parseLocale(code))} label={t.shell.language} />}
    />
  );
}
