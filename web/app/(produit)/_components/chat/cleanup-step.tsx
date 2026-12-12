"use client";

import { useT } from "@/components/locale";
import { StepBar } from "@/components/kit/card/step-bar";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import {
  cardOperation,
  cardShown,
  cleanupButtons,
  cleanupCardButtons,
  stepLines,
  type CleanupStep as Step,
  type CleanupWords,
} from "@/lib/cleanup";
import type { CardAnswer } from "@/lib/guided";
import type { OnGuided } from "./guided-step";
import { asideControls, type Aside } from "./step-controls";
import { ProposalCard } from "./proposal-card";
import { TypedKeys, TypingScope, useWritten } from "./typing";

/** What the PO's message shows for a card's answer (code reads the button, not these words). */
function saidOf(answer: CardAnswer, w: CleanupWords): string {
  switch (answer.action) {
    case "edit":
      return w.said.edit(answer.title);
    case "apply":
    case "reject":
    case "later":
    case "excluded":
      return w.said[answer.action];
    default:
      return w.said.apply;
  }
}

/**
 * A step of the backlog's guided cleanup in René's chat (LT 5c, rev 2 layer 4b), drawn from its data: why code refused
 * it, what the PO's answer did, the entry, a resume, « Point 2 sur 5 · » and why the card, a stop or the end; then the
 * card on screen (the proposal's own card, with the cleanup's answers: a need's fate where there is one to choose, LT
 * 5b), and the step bar's « Passer » / « Arrêter » (icons alone, under the card: its look has no footer), or
 * « Reprendre ». All of it is code's: René's lines carry his rule (`VoiceRule`), no model chip; the card keeps its look.
 * Only the thread's latest entry answers (an older one is its memory, its card without buttons).
 */
export function CleanupStep({ step, onGuided, latest = true }: { step: Step; onGuided?: OnGuided; latest?: boolean }) {
  const t = useT();
  const w = t.chat.cleanup;
  const lines = stepLines(step, w);
  const buttons = onGuided ? cleanupButtons(step, latest) : { decide: false, aside: [] };
  const shown = cardShown(step);
  const candidate = step.view?.candidate ?? null;
  // The PO answers what they can read: the buttons wait, calmly disabled, until René has written the step.
  const written = useWritten();

  const press = (action: Aside) =>
    void onGuided?.(
      { action, flow: "cleanup", ...(shown !== null && action !== "resume" ? { proposal_id: shown } : {}) },
      w.said[action],
    );
  const decide = async (answer: CardAnswer) => {
    if (!onGuided || shown === null) return;
    await onGuided({ ...answer, proposal_id: shown, flow: "cleanup" }, saidOf(answer, w));
  };

  const controls = asideControls(buttons.aside, w, press);
  const bar = controls.length > 0 ? <StepBar controls={controls} labels="icons" disabled={!written} /> : null;
  return (
    <div className="flex flex-col gap-2 text-sm">
      {lines.length > 0 && (
        <VoiceRule className="flex flex-col gap-2">
          {lines.map((line, i) => (
            <p key={i} role={i === 0 && step.refused ? "status" : undefined} className={i === 0 && step.refused ? "text-xs text-warn" : undefined}>
              <TypedKeys at={`000.${String(i).padStart(3, "0")}`} text={line} />
            </p>
          ))}
        </VoiceRule>
      )}
      {shown !== null ? (
        <TypingScope at="001">
          <ProposalCard
            proposalId={shown}
            onDecide={onGuided ? decide : undefined}
            decidable={buttons.decide}
            offered={candidate ? cleanupCardButtons(cardOperation(candidate)) : undefined}
            steps={bar ?? undefined}
          />
        </TypingScope>
      ) : (
        bar
      )}
    </div>
  );
}
