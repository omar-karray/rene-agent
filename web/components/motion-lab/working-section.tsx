"use client";

import { ChevronRight, Hammer } from "lucide-react";
import { WorkingRow, WRITING } from "@/app/(produit)/_components/chat/writing-status";
import { fr } from "@/lib/i18n/fr";
import { ChatWindowReplica, PoMessage, TitleWords } from "./chat-replica";
import { CloseUp, LabSection, LoopButton, Switcher, useTake, type Take } from "./controls";
import { LabMark, markMotion } from "./lab-mark";
import { TODAY, variantOf, type Choice } from "./picks";
import type { SectionProps } from "./section-props";

const t = fr;

/** The eight where René works (SPEC.md §6: 24 px and up, the chat header while René works). */
export const WORKING_EIGHT_PX = 28;

/**
 * 3 · René working, mid-turn: the window's header with the eight on the working loop (the product shows no eight at
 * work today: this is the spec's place for it), a tool running, and the « René écrit… » status row with the small
 * four's loop. « Today's » is the product's own row (writing-status.tsx's `WorkingRow`, the slow wave).
 */
export function WorkingSection({ picks, onPick, reduced }: SectionProps) {
  const small = useTake("small");
  const eight = useTake("working");
  const smallLoops = picks.small === TODAY ? !reduced : markMotion(variantOf(picks.small), reduced) === "loop";
  const eightLoops = markMotion(variantOf(picks.working), reduced) === "loop";
  return (
    <LabSection
      id="working"
      n={3}
      title="René working"
      source="replica"
      note="« Today's » status row is the product's WorkingRow (real); the other three draw the same row with the port's four. The window, the PO's message and the tool row are replicas (chat provider, no API). The eight in the header is the spec's place for René at work: the product has none there today."
      controls={
        <>
          <Switcher momentId="small" value={picks.small} onChange={(c) => onPick("small", c)} />
          <LoopButton take={small} disabled={!smallLoops} />
          <Switcher momentId="working" value={picks.working} onChange={(c) => onPick("working", c)} />
          <LoopButton take={eight} disabled={!eightLoops} />
        </>
      }
    >
      <div className="flex flex-wrap items-start gap-8">
        <ChatWindowReplica
          className="h-[400px]"
          title={
            <>
              <span data-take="working" className="flex">
                <LabMark shape="eight" variantId={variantOf(picks.working)} size={WORKING_EIGHT_PX} play={eight.play} reduced={reduced} />
              </span>
              <TitleWords title="Bugs critiques de la semaine" />
            </>
          }
        >
          <PoMessage text="Quels bugs critiques sont remontés cette semaine ?" time="10:42" />
          <div className="rounded-lg border bg-muted/30 text-xs">
            <div className="flex w-full items-center gap-2 px-2.5 py-1.5">
              <Hammer className="tool-tap size-3.5 text-muted-foreground" aria-hidden />
              <span className="font-medium">{t.chat.toolGroup.working(2)}</span>
              <ChevronRight className="ml-auto size-3.5 text-muted-foreground" aria-hidden />
            </div>
          </div>
          <StatusRow choice={picks.small} take={small} reduced={reduced} className="text-xs" />
        </ChatWindowReplica>
        <CloseUp label="Close-up, × 3: the status row and the header's eight">
          <StatusRow choice={picks.small} take={small} reduced={reduced} className="text-xs" />
          <span data-take="working" className="flex">
            <LabMark shape="eight" variantId={variantOf(picks.working)} size={WORKING_EIGHT_PX} play={eight.play} reduced={reduced} />
          </span>
        </CloseUp>
      </div>
    </LabSection>
  );
}

/** « René écrit… » with the small four: the product's own row for « today's », the same row with the port's four else. */
function StatusRow({ choice, take, reduced, className }: { choice: Choice; take: Take; reduced: boolean; className?: string }) {
  if (choice === TODAY) {
    return (
      <div data-take="small" key={`today-${take.play}`}>
        <WorkingRow status={WRITING} turn={null} t={t} className={className} />
      </div>
    );
  }
  return (
    <div data-take="small">
      <p className={`flex h-6 min-w-0 items-center gap-2 text-muted-foreground ${className ?? ""}`}>
        <LabMark shape="four" variantId={variantOf(choice)} size={16} play={take.play} reduced={reduced} />
        <span className="truncate">{t.chat.writing.announce}</span>
      </p>
    </div>
  );
}
