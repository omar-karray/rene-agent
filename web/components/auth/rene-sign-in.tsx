"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { setLocale, useLocale } from "@/components/locale";
import { INTRO_WORDS, ReneIntroMark } from "@/components/kit/rene-hero";
import { LanguageSwitch } from "@/components/kit/auth/language-switch";
import { SignInScreen, type SignInAccount } from "@/components/kit/auth/sign-in";
import type { Credentials, SignInView } from "@/components/kit/auth/states";
import { sessionAccount, SIGNED_OUT_HREF, signIn, signOut } from "@/lib/auth";
import { BRAND } from "@/lib/brand";
import { DICTIONARIES, LOCALES, parseLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/*
 * René's sign-in: the auth kit's screen with René's name, its mark and its line, both in René's violet (the screen's
 * two violet touches, René's identity only), arriving with René's main intro (`intro-relay`, played once: the eight in
 * the mark slot, the name and the line in its steps, rene-hero.tsx), the fiction notice and the product's words (French
 * by default, English through the switch, lib/i18n). The form posts to René's own sign-in (`POST /api/auth/sign-in`,
 * ADR-122, lib/auth): let in, a full page load to where the API says (the way back the gate gave, when it is one of
 * our addresses, else home); refused, the kit's error or « too many tries » line. The API words nothing; the
 * dictionaries do. The kit's mock stays for /kit-preview only.
 */

/** The fields as the PO left them, for the views that show a try (error, locked, loading). */
const DEMO_FIELDS = { username: "lou.bernard", password: "not-a-real-password" };

/** The eight beside the name (the spec's intros are drawn for 64 to 96 px; the motion lab's pick, 88). */
export const SIGN_IN_MARK_PX = 88;

/**
 * `returnTo` is the way back as the screen shows it (a path of this site, or none); `rd` is the gate's `?rd=` as it
 * came (a path, or the whole address of Plane or Mailpit): the API alone decides whether to keep it.
 */
export function ReneSignIn({ view, returnTo, rd }: { view: SignInView; returnTo: string | null; rd: string | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const redirect = useRef("/");
  // « access denied »: the gate sent a signed-in person here (a page their group may not open); who they are
  const [signedIn, setSignedIn] = useState<SignInAccount | null>(null);
  useEffect(() => {
    if (view !== "denied") return;
    fetch("/api/auth/session", { cache: "no-store" })
      .then((response) => response.json())
      .then((body: unknown) => setSignedIn(sessionAccount(body)))
      .catch(() => setSignedIn(null));
  }, [view]);
  const submit = useCallback(
    async (credentials: Credentials) => {
      const answer = await signIn({ ...credentials, returnTo: rd }, fetch);
      redirect.current = answer.redirect;
      return answer.result;
    },
    [rd],
  );
  const tried = view === "error" || view === "locked" || view === "loading";
  const languages = LOCALES.map((code) => ({ code, short: code.toUpperCase(), name: t.shell.languages[code] }));
  return (
    <SignInScreen
      brand={{
        name: BRAND.name,
        mark: <ReneIntroMark intro="relay" size={SIGN_IN_MARK_PX} />,
        nameClassName: INTRO_WORDS.name,
        tagline: t.auth.tagline,
        taglineClassName: cn("text-ai", INTRO_WORDS.line),
        notice: t.auth.fiction,
      }}
      words={t.auth.signIn}
      view={view}
      returnTo={returnTo}
      account={view === "denied" ? signedIn : null}
      initial={tried ? DEMO_FIELDS : undefined}
      onSubmit={submit}
      onSignedIn={() => window.location.assign(redirect.current)}
      signOutHref={SIGNED_OUT_HREF}
      onSignOut={signedIn ? () => void signOut(fetch, (href) => window.location.assign(href)) : undefined}
      aside={<LanguageSwitch options={languages} current={locale} onChange={(code) => setLocale(parseLocale(code))} label={t.shell.language} />}
    />
  );
}
