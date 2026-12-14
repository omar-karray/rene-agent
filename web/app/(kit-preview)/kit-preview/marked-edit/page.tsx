import type { Metadata } from "next";
import type { ReactNode } from "react";
import { MarkedText } from "@/components/kit/marked/marked-text";
import { PersonChip, PersonMark } from "@/components/kit/person-mark";
import { ReneMark } from "@/components/kit/rene-mark";
import { LiveField, WORDS } from "./live";

export const metadata: Metadata = { title: "Marked edit · kit preview", robots: { index: false } };

const BASE = "Répartition des quotas API par jeton ou par service";
const SHORT = "Répartition des quotas API par jeton";
const REPLACED = "Répartition des quotas API entre les jetons d'un même espace";
const STORY = "Étant donné un espace avec trois jetons, quand l'un d'eux atteint son quota, alors l'administrateur est prévenu";
const STORY_EDITED =
  "Étant donné un espace avec trois jetons, quand l'un d'eux atteint 80 % de son quota, alors l'administrateur reçoit un e-mail";

function State({ id, title, note, children }: { id: string; title: string; note: string; children: ReactNode }) {
  return (
    <figure id={id} className="flex w-full max-w-[480px] flex-col gap-2 p-2">
      <figcaption className="flex flex-col gap-0.5">
        <span className="text-xs font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{note}</span>
      </figcaption>
      {children}
    </figure>
  );
}

const agent = <ReneMark size={12} />;
const person = <PersonMark label="Edited by you" />;

/**
 * The marked edit's look page (`/kit-preview/marked-edit`, ADR-127 rule 5, the owner's board 2), in English: the
 * states the board draws, each field live (type, delete, ⌘Z, Esc), the read-only twin, the person's mark and chip.
 */
export default function Page() {
  return (
    <main lang="en" className="mx-auto flex w-full max-w-6xl flex-col gap-8 p-10">
      <header className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">Marked edit</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          One field for a text the agent wrote and a person edits: the agent&apos;s words violet, the person&apos;s on their
          band, the agent&apos;s removed words struck while the field is open. The runs are a word diff computed by code.
        </p>
      </header>
      <section className="grid grid-cols-1 gap-x-6 gap-y-8 min-[1100px]:grid-cols-3 min-[760px]:grid-cols-2">
        <State id="rest" title="Rest" note="The agent's words in its violet, its mark in front. No box: a text.">
          <p className="text-sm leading-5 font-medium" lang="fr">
            <span className="mr-1 inline-flex align-middle">{agent}</span>
            <MarkedText base={BASE} value={BASE} words={WORDS} />
          </p>
        </State>
        <State id="focus" title="Focus" note="A quiet well, the ring in the person's line; the caret is theirs.">
          <LiveField id="focus" base={BASE} initial={BASE} leading={agent} />
        </State>
        <State id="inserting" title="The person adds" note="Typed words land on the band; the agent's around them stay violet.">
          <LiveField id="inserting" base={SHORT} initial={`${SHORT}, par service ou par projet client`} leading={agent} />
        </State>
        <State id="replacing" title="The person replaces" note="The agent's words struck while the field is open, the person's on the band after.">
          <LiveField id="replacing" base={BASE} initial={REPLACED} leading={agent} />
        </State>
        <State id="deleting" title="The person removes" note="Struck while the field is open, so the person sees what goes. ⌘Z brings them back.">
          <LiveField id="deleting" base={BASE} initial={SHORT} leading={agent} />
        </State>
        <State id="saved" title="Saved" note="Struck words are gone; the runs stay side by side. The mark goes to whoever wrote last.">
          <p className="text-sm leading-5 font-medium" lang="fr">
            <span className="mr-1 inline-flex align-middle">{person}</span>
            <MarkedText base={BASE} value={REPLACED} words={WORDS} />
          </p>
        </State>
      </section>
      <section className="grid grid-cols-1 gap-x-6 gap-y-8 min-[760px]:grid-cols-2">
        <State id="long" title="A long field" note="Multiline: Enter starts a line, ⌘Enter saves. Two separate edits stay two.">
          <LiveField id="long" base={STORY} initial={STORY_EDITED} multiline />
        </State>
        <State id="twin" title="The read-only twin" note="The same runs, no caret: in the agent's violet, or in the text's own ink as a screen shows them.">
          <div className="flex flex-col gap-2 text-sm leading-5" lang="fr">
            <MarkedText base={STORY} value={STORY_EDITED} words={WORDS} />
            <MarkedText base={STORY} value={STORY_EDITED} words={WORDS} agentClassName="" />
            <MarkedText base={STORY} value={STORY_EDITED} words={WORDS} showDeleted />
          </div>
        </State>
        <State id="marks" title="The person's mark and chip" note="The glyph in the person's ink; the chip on their band and ring.">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <PersonChip word="Vous" title="Edited by you" />
            <span className="inline-flex items-center gap-1 font-medium">
              {person} Répartir les quotas API par jeton ou par service
            </span>
          </div>
        </State>
      </section>
    </main>
  );
}
