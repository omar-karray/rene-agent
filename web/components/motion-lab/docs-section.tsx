"use client";

import { BRAND } from "@/lib/brand";
import { LabSection, ReplayButton, Switcher, useTake } from "./controls";
import { LabMark } from "./lab-mark";
import { introOf, type SectionProps } from "./section-props";
import { SIGN_IN_HERO_PX } from "./sign-in-section";

/** The docs landing's words (docs/site/src/components/Landing.astro, English: the site's reference language). */
const LANDING = {
  docs: "Read the documentation",
  pitch: [
    "It reads customer feedback from every channel, prioritizes the requests,",
    "writes the user stories, and pushes them to Plane once the Product Owner has approved them.",
  ],
} as const;

/**
 * 7 · The docs home: a mock of the docs site's landing hero (Astro, not in this app; always black, René's violet its one
 * accent): the name and its line on the left with the mark beside them playing the picked intro, the ways in on the
 * right, the sentence under them, the film's place below.
 */
export function DocsSection({ picks, onPick, reduced }: SectionProps) {
  const take = useTake("intro");
  const intro = introOf(picks);
  return (
    <LabSection
      id="docs"
      n={7}
      title="Docs home"
      source="mock"
      note="A mock of the docs site's landing hero (docs/site, Astro: not in this app). Always dark, as the landing is; the same eight at 88 px and the same intro as the sign-in, beside « René » and its line."
      controls={
        <>
          <Switcher momentId="intro" value={picks.intro} onChange={(c) => onPick("intro", c)} />
          <ReplayButton take={take} />
        </>
      }
    >
      <div className="dark overflow-hidden rounded-xl border border-white/10 bg-[#0b0b0c] text-foreground" data-mock="docs-home">
        <div className="flex flex-col gap-6 px-10 pt-10 pb-8" key={`${intro}-${take.play}`} data-take="intro">
          <div className="flex flex-wrap items-end justify-between gap-6">
            <div className="flex items-center gap-4">
              <LabMark shape="eight" variantId={intro} size={SIGN_IN_HERO_PX} play={take.play} reduced={reduced} />
              <div className="flex flex-col gap-1.5">
                <p className="rene-in-name text-5xl leading-none font-semibold tracking-[-0.03em]">{BRAND.name}</p>
                <p className="rene-in-line text-lg text-ai">{BRAND.role.en}</p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-sm" aria-hidden>
              <span className="rounded-lg bg-ai px-3.5 py-2 font-medium text-[#0b0b0c]">{LANDING.docs} →</span>
              <span className="rounded-lg border border-white/15 px-3.5 py-2">GitHub</span>
              <span className="px-2 font-mono text-xs text-muted-foreground">FR</span>
            </div>
          </div>
          <p className="max-w-4xl text-base leading-relaxed text-muted-foreground">
            {LANDING.pitch[0]} {LANDING.pitch[1]}
          </p>
          <div className="flex h-40 items-center justify-center rounded-lg border border-dashed border-white/10 text-xs text-muted-foreground">
            The product film plays here (SystemFilm)
          </div>
        </div>
      </div>
    </LabSection>
  );
}
