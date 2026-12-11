"use client";

import { useState } from "react";
import { LanguageSwitch } from "./language-switch";
import { mockSignIn } from "./mock";
import { SignInScreen, type SignInAccount, type SignInBrand } from "./sign-in";
import type { SignInView } from "./states";
import { SIGN_IN_WORDS_EN } from "./words";

/*
 * The kit's sign-in with a placeholder brand (the kit preview route, `/kit-preview/sign-in`): what a new project gets
 * before it names itself. No product's name, words or logo; the language switch shows the slot (it only marks a
 * choice here); the form answers through the mock.
 */

export const PLACEHOLDER_BRAND: SignInBrand = {
  name: "Product name",
  tagline: "One line on what the product does, for whom",
  notice: "A small notice: a fiction or legal line, when the product needs one.",
};

export const SAMPLE_ACCOUNT: SignInAccount = { name: "Sam Rivera", id: "sam.rivera@example.com" };
/** The fields as a person left them, for the views that show a try (error, locked, loading). */
export const SAMPLE_FIELDS = { username: "sam.rivera", password: "not-a-real-password" };

const LANGUAGES = [
  { code: "en", short: "EN", name: "English" },
  { code: "fr", short: "FR", name: "Français" },
] as const;

export function SignInPreview({ view, returnTo }: { view: SignInView; returnTo: string | null }) {
  const [language, setLanguage] = useState("en");
  const [submit] = useState(() => mockSignIn());
  const tried = view === "error" || view === "locked" || view === "loading";
  return (
    <SignInScreen
      brand={PLACEHOLDER_BRAND}
      words={SIGN_IN_WORDS_EN}
      view={view}
      returnTo={returnTo}
      account={view === "denied" ? SAMPLE_ACCOUNT : null}
      initial={tried ? SAMPLE_FIELDS : undefined}
      onSubmit={submit}
      signOutHref="?state=signed-out"
      aside={<LanguageSwitch options={LANGUAGES} current={language} onChange={setLanguage} label="Language" />}
    />
  );
}
