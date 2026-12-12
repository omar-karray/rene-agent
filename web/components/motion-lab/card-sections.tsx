"use client";

import { Pause, SkipForward } from "lucide-react";
import { ActionRow } from "@/components/kit/card/action-row";
import { CardFrame } from "@/components/kit/card/card-frame";
import { Note } from "@/components/kit/card/note";
import { StepBar } from "@/components/kit/card/step-bar";
import { InfoChip } from "@/components/kit/info-chip";
import { ObjectKey } from "@/components/object-key";
import { fr } from "@/lib/i18n/fr";
import { CloseUp, LabSection, LoopButton, ReplayButton, Switcher, useTake, type Take } from "./controls";
import { LabMark, markMotion } from "./lab-mark";
import { variantOf, type Picks } from "./picks";
import type { SectionProps } from "./section-props";

/*
 * 4 · René waiting on the PO and 5 · a story sent to Plane, on the cards kit (components/kit/card/: the outline look
 * with its footer band, the note, the action row, the step bar) with René's French words. The cards' contents are
 * invented (REQ-272, FB-901, US-41, CAD-17); nothing is sent.
 */

const t = fr;
const p = t.changes.proposal;
const g = t.chat.guided;
const noop = () => {};

/** The eight beside the waiting card (24 px and up). */
export const WAITING_EIGHT_PX = 28;

export function WaitingSection({ picks, onPick, reduced }: SectionProps) {
  const eight = useTake("waiting");
  const small = useTake("small-waiting");
  return (
    <LabSection
      id="waiting"
      n={4}
      title="René waiting on the PO"
      source="real"
      note="The cards kit's own components (CardFrame outline with its footer, Note, ActionRow: Valider · Modifier · Autres choix, StepBar) with René's words; the contents are invented. The eight's line above the card and the four inside the « en attente » chip are the spec's places: the product shows neither today."
      controls={
        <>
          <Switcher momentId="waiting" value={picks.waiting} onChange={(c) => onPick("waiting", c)} />
          <LoopButton take={eight} disabled={!loops(picks, "waiting", reduced)} />
          <Switcher momentId="small-waiting" value={picks["small-waiting"]} onChange={(c) => onPick("small-waiting", c)} />
          <LoopButton take={small} disabled={!loops(picks, "small-waiting", reduced)} />
        </>
      }
    >
      <div className="flex flex-wrap items-start gap-8">
        <div className="flex w-[400px] max-w-full flex-col gap-2">
          <WaitingLine picks={picks} take={eight} reduced={reduced} />
          <CardFrame
            look="outline"
            head={
              <>
                <h3 className="flex min-w-0 flex-wrap items-baseline gap-x-2 font-semibold">
                  <span>{p.titles.place}</span>
                  <span className="font-mono text-xs font-medium text-muted-foreground">{`${p.types.request} REQ-272`}</span>
                </h3>
                <WaitingChip picks={picks} take={small} reduced={reduced} />
              </>
            }
            footer={
              <StepBar
                placement="footer"
                position={{ current: 2, total: 5 }}
                progress={g.progress(2, 5)}
                item={<ObjectKey type="feedback" id={901} />}
                step={g.step(1, 2)}
                controls={[
                  { id: "skip", label: g.said.skip, hint: g.said.skip, icon: SkipForward, onPress: noop },
                  { id: "stop", label: g.said.stop, hint: g.said.stop, icon: Pause, onPress: noop },
                ]}
              />
            }
          >
            <p lang="fr">{p.lines.place("FB-901", null, "REQ-272")}</p>
            <blockquote lang="fr" className="border-l-2 pl-2.5 text-xs leading-relaxed text-ai">
              « Impossible d&apos;exporter le planning en PDF depuis la vue mensuelle. »
            </blockquote>
            <Note>{p.waiting}</Note>
            <ActionRow
              actions={[
                { id: "apply", label: p.validate, tone: "primary", onSelect: noop },
                { id: "edit", label: p.edit, tone: "secondary", onSelect: noop },
              ]}
              menu={{
                label: t.chat.cards.more,
                items: [
                  { id: "later", label: p.later, description: t.chat.cards.hints.later, onSelect: noop },
                  { id: "excluded", label: p.excluded, description: t.chat.cards.hints.excluded, onSelect: noop },
                ],
              }}
            />
          </CardFrame>
        </div>
        <CloseUp label="Close-up, × 3: the eight's line and the chip">
          <WaitingLine picks={picks} take={eight} reduced={reduced} />
          <WaitingChip picks={picks} take={small} reduced={reduced} />
        </CloseUp>
      </div>
    </LabSection>
  );
}

const loops = (picks: Picks, id: "waiting" | "small-waiting", reduced: boolean) =>
  markMotion(variantOf(picks[id]), reduced) === "loop";

/** René, waiting on the PO: the eight on the waiting loop, then the words (mocked: no product line says it yet). */
function WaitingLine({ picks, take, reduced }: { picks: Picks; take: Take; reduced: boolean }) {
  return (
    <p className="flex items-center gap-2 text-xs text-muted-foreground" data-take="waiting">
      <LabMark shape="eight" variantId={variantOf(picks.waiting)} size={WAITING_EIGHT_PX} play={take.play} reduced={reduced} />
      <span lang="fr">En attente de votre décision</span>
    </p>
  );
}

/** The card's status chip with the chip-size four (12 px) on the small waiting loop. */
function WaitingChip({ picks, take, reduced }: { picks: Picks; take: Take; reduced: boolean }) {
  return (
    <InfoChip data-take="small-waiting">
      <LabMark shape="four" variantId={variantOf(picks["small-waiting"])} size={12} play={take.play} reduced={reduced} />
      {p.statuses.waiting}
    </InfoChip>
  );
}

export function SentSection({ picks, onPick, reduced }: SectionProps) {
  const take = useTake("sent");
  const pushed = (
    <p className="flex items-center gap-1.5 text-xs text-ok" data-take="sent">
      <LabMark shape="four" variantId={variantOf(picks.sent)} size={16} play={take.play} reduced={reduced} />
      <span lang="fr">{t.stories.pushed("CAD-17")}</span>
    </p>
  );
  return (
    <LabSection
      id="sent"
      n={5}
      title="Sent"
      source="real"
      note="The cards kit's CardFrame (outline) holding an invented story; the « Envoyée dans Plane : CAD-17 » line is the product's words and ink (story-card.tsx), with the four at 16 px playing the sent pulse once."
      controls={
        <>
          <Switcher momentId="sent" value={picks.sent} onChange={(c) => onPick("sent", c)} />
          <ReplayButton take={take} />
        </>
      }
    >
      <div className="flex flex-wrap items-start gap-8">
        <CardFrame
          look="outline"
          className="w-[400px] max-w-full"
          head={
            <>
              <h3 lang="fr" className="flex min-w-0 flex-wrap items-baseline gap-x-2 font-semibold">
                <span>Exporter le planning en PDF</span>
                <ObjectKey type="story" id={41} className="text-xs font-medium text-muted-foreground" />
              </h3>
              <InfoChip>{t.stories.statusShort.pushed}</InfoChip>
            </>
          }
        >
          <p lang="fr" className="leading-relaxed">
            <span className="text-muted-foreground">{t.stories.fields.as_a}</span> cheffe de projet,{" "}
            <span className="text-muted-foreground">{t.stories.fields.i_want}</span> exporter le planning mensuel en PDF,{" "}
            <span className="text-muted-foreground">{t.stories.fields.so_that}</span> je puisse le partager avec le client.
          </p>
          {pushed}
        </CardFrame>
        <CloseUp label="Close-up, × 3: the sent line">{pushed}</CloseUp>
      </div>
    </LabSection>
  );
}
