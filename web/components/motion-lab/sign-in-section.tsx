"use client";

import { useState } from "react";
import { LanguageSwitch } from "@/components/kit/auth/language-switch";
import { mockSignIn } from "@/components/kit/auth/mock";
import { SignInScreen } from "@/components/kit/auth/sign-in";
import { BRAND } from "@/lib/brand";
import { fr } from "@/lib/i18n/fr";
import { LabSection, ReplayButton, Switcher, useTake } from "./controls";
import { LabMark } from "./lab-mark";
import { introOf, type SectionProps } from "./section-props";

const LANGUAGES = [
  { code: "fr", short: "FR", name: fr.shell.languages.fr },
  { code: "en", short: "EN", name: fr.shell.languages.en },
] as const;

/** The hero's size on the sign-in (SPEC.md §6: intros at 64–96 px; the brief: 88). */
export const SIGN_IN_HERO_PX = 88;

/**
 * 1 · The sign-in: the auth kit's screen with René's words (`/connexion` draws the same `SignInScreen`), its mark slot
 * playing the picked intro, « René » and the violet line entering with it. The form answers through the kit's mock.
 */
export function SignInSection({ picks, onPick, reduced }: SectionProps) {
  const take = useTake("intro");
  const [submit] = useState(() => mockSignIn());
  const intro = introOf(picks);
  const t = fr;
  return (
    <LabSection
      id="sign-in"
      n={1}
      title="Sign-in"
      source="real"
      note="The auth kit's SignInScreen with René's French words, as /connexion draws it; the mark slot holds the eight at 88 px playing the intro, « René » takes .rene-in-name and the line .rene-in-line. Framed to 600 px high."
      controls={
        <>
          <Switcher momentId="intro" value={picks.intro} onChange={(c) => onPick("intro", c)} />
          <ReplayButton take={take} />
        </>
      }
    >
      <div className="overflow-hidden rounded-xl border [&_[data-sign-in]]:min-h-[600px]" data-take="intro">
        <SignInScreen
          key={`${intro}-${take.play}`}
          brand={{
            name: BRAND.name,
            nameClassName: "rene-in-name",
            mark: <LabMark shape="eight" variantId={intro} size={SIGN_IN_HERO_PX} play={take.play} reduced={reduced} />,
            tagline: t.auth.tagline,
            taglineClassName: "text-ai rene-in-line",
            notice: t.auth.fiction,
          }}
          words={t.auth.signIn}
          onSubmit={submit}
          aside={<LanguageSwitch options={LANGUAGES} current="fr" onChange={() => {}} label={t.shell.language} />}
        />
      </div>
    </LabSection>
  );
}
