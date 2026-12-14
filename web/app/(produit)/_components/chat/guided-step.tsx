"use client";

import { useEffect, useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import { useT } from "@/components/locale";
import { StepBar, type StepControl } from "@/components/kit/card/step-bar";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  GUIDED_KEY,
  askChoices,
  askLine,
  askOpen,
  betweenOf,
  endedOf,
  isCurrent,
  movedLine,
  notesShown,
  passedItems,
  refusalLine,
  replacedCard,
  rereadCard,
  saidOf,
  stageCard,
  stateLines,
  stepButtons,
  storyLines,
  tallyItems,
  type CardAnswer,
  type GuidedButton,
  type GuidedEntry,
  type GuidedStep as Step,
  type PraiseLine,
} from "@/lib/guided";
import { isCleanup } from "@/lib/cleanup";
import { formatKey } from "@/lib/keys";
import { ObjectKey } from "@/components/object-key";
import { AiText } from "../ai";
import { Num } from "../text";
import { CleanupStep } from "./cleanup-step";
import { ProposalCard } from "./proposal-card";
import { AnalysisEnded, NeedsValidated, StageCardView } from "./stage-cards";
import { asideControls, type Aside } from "./step-controls";

import { Typed, TypedChip, TypedKeys, TypingScope, useWritten } from "./typing";

/*
 * Its places, in the order René writes them (typing.tsx; lib/typing.ts `fieldKey`): what the PO's answer did (000), the
 * story (001.n), the question (002), the notes (004.n), where the session stands (005.n its lines; 006.n the tally,
 * 006.1n the cards passed without the PO), then the card (007: its step bar last, in its footer, 007.900.n), or the
 * step bar alone when no card shows (008.n). Its answers open once all of it is written.
 */

/**
 * Sends the PO's answer as their message (`said`, what the thread shows) with the button code reads
 * (`Message.guided`): the step runs on the session, never through the model. No button: the words themselves, which
 * code hears as the answer it waits for (a typed « oui », « les nouveaux »).
 */
export type OnGuided = (button: GuidedButton | null, said: string) => Promise<void>;

/**
 * A guided step in René's chat: the analysis's (`AnalysisStep`), or the backlog's cleanup (`flow: "cleanup"`, rev 2
 * layer 4b, `CleanupStep`). The same thread entry, answered the same way (`OnGuided`); each loop draws its own.
 */
export function GuidedStep({ step, onGuided, latest = true }: { step: GuidedEntry; onGuided?: OnGuided; latest?: boolean }) {
  return isCleanup(step) ? (
    <CleanupStep step={step} onGuided={onGuided} latest={latest} />
  ) : (
    <AnalysisStep step={step} onGuided={onGuided} latest={latest} />
  );
}

/**
 * A step of « Analyser les retours » in René's chat (TC.37, rev 2 layer 4a), drawn from its data: why code refused it,
 * or René's story (what the PO's answer did, each feedback read and what it held), his question with its two answers,
 * its notes and where the session stands (a pause and the feedback left, a crash, a wait for the model, the end), then
 * the need's card (P3's card: Valider · Modifier · « Autres choix ») with the step bar in its footer (the owner's pick,
 * 2026-12-12): the dots, « Retour 2 sur 5 », the feedback's key, « Proposition 1 sur 2 », « Passer » / « Arrêter ». With
 * no card on screen, the bar stands alone in its place. All of it is code's: René's lines carry his rule (`VoiceRule`,
 * neutral ink, no model chip); the card keeps René's words violet, as everywhere.
 *
 * Only an entry that still shows where the session stands offers its answers (`stepButtons`, `askOpen`: a question,
 * only while it is the thread's latest entry); an older one is the thread's memory, its card without buttons. « Non »
 * to a question (`dismiss`) moved nothing: its entry says so, and nothing else.
 */
function AnalysisStep({ step, onGuided, latest = true }: { step: Step; onGuided?: OnGuided; latest?: boolean }) {
  const t = useT();
  const w = t.chat.guided;
  const live = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided, enabled: onGuided !== undefined });
  // « Réanalyser » (René logic 2): the new proposal shows in the place of the card it was pressed on, with that
  // step's answers; the reread step itself says only what René did, under it.
  const rereads = useRereads(step);
  const card = replacedCard(step, rereads);
  const ownCard = rereadCard(step) === null;
  const buttons = onGuided && ownCard ? stepButtons(card, live.data) : { decide: false, aside: [] };
  const view = card.view;
  const proposalId = view?.proposal_id ?? null;
  const asked = step.asked ?? null;
  const choices = asked && onGuided && askOpen(step, live.data, latest) ? askChoices(asked, w) : [];
  const dismissed = step.move === "dismiss" && step.refused === null;

  const press = (action: Aside) =>
    void onGuided?.({ action, ...(proposalId !== null && action !== "resume" ? { proposal_id: proposalId } : {}) }, w.said[action]);
  const decide = async (answer: CardAnswer) => {
    if (!onGuided || proposalId === null) return;
    await onGuided({ ...answer, proposal_id: proposalId }, saidOf(answer, w));
  };

  const told = refusalLine(step, w) ?? movedLine(step, w);
  const story = storyLines(step, w);
  const state = stateLines(step, w);
  // René asked, or the PO said « Non »: the question is the step, no place in the queue (as the API's text).
  const placed = view !== null && !asked && !dismissed && ownCard;
  // René's question about the card on screen (a typed « non »): the card is the entry above, its answers here.
  const showsCard = placed && proposalId !== null && (view.status === "waiting" || view.status === "paused");
  // The PO answers what they can read: the buttons wait, calmly disabled, until René has written the step.
  const written = useWritten();
  const controls = dismissed ? [] : asideControls(buttons.aside, w, press);
  const bar = (at: string, placement: "footer" | "below") => (
    <Progress step={placed ? card : null} at={at} controls={controls} placement={placement} disabled={!written} />
  );
  const where = step.view !== null && !asked && !dismissed && hasWhere(step, state);
  const lines = told !== null || story.length > 0 || asked !== null || where;
  // The two-step analysis (ADR-127): a step behind folds to its head above René's lines; the step's card waiting now
  // answers only as the thread's latest entry; between two feedback, « Retour suivant » and « Arrêter là ».
  const staged = ownCard && !asked ? stageCard(card) : null;
  const stageLive = staged !== null && onGuided !== undefined && latest && isCurrent(card, live.data) && live.data?.status === "waiting";
  const settled = step.story?.stage?.told === "needs_validated" ? step.story.stage.feedback_id : null;
  const ended = endedOf(step);
  const between = onGuided && latest ? betweenOf(step, live.data) : null;
  const w2 = w.stage;
  return (
    <div className="flex flex-col gap-2 text-sm">
      {settled !== null && <NeedsValidated feedbackId={settled} />}
      {ended && <AnalysisEnded feedbackId={ended.feedbackId} routed={ended.routed} />}
      {lines && (
        <VoiceRule className="flex flex-col gap-2">
          {told && (
            <p
              role={step.refused ? "status" : undefined}
              // What the PO's answer did (« C'est fait : le besoin … rejoint REQ-n »): René's reaction, said once, here
              // and never in the card (René logic 2), as his other lines are; a refusal, a calm warning.
              className={step.refused ? "text-xs text-warn" : undefined}
            >
              <Typed at="000" text={told} />
            </p>
          )}
          {story.length > 0 && (
            <div className="flex flex-col gap-1">
              {story.map((line, i) =>
                typeof line === "string" ? (
                  <p key={i}>
                    <TypedKeys at={`001.${String(i).padStart(3, "0")}`} text={line} />
                  </p>
                ) : (
                  <Praise key={i} line={line} at={`001.${String(i).padStart(3, "0")}`} />
                ),
              )}
            </div>
          )}
          {asked && (
            <p>
              <TypedKeys at="002" text={askLine(asked, w)} />
            </p>
          )}
          {where && <Where step={step} lines={state} />}
        </VoiceRule>
      )}
      {choices.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {choices.map((choice, i) => (
            <Button
              key={choice.id}
              size="xs"
              variant={i === 0 ? "default" : "outline"}
              disabled={!written}
              onClick={() => void onGuided?.(choice.button, choice.said)}
            >
              {choice.label}
            </Button>
          ))}
        </div>
      )}
      {between && (
        <div className="flex flex-wrap gap-2">
          <Button
            size="xs"
            disabled={!written}
            onClick={() => void onGuided?.({ action: "resume" }, w2.next(between.next === null ? null : formatKey("feedback", between.next)))}
          >
            {w2.next(between.next === null ? null : formatKey("feedback", between.next))}
          </Button>
          <Button size="xs" variant="outline" disabled={!written} onClick={() => void onGuided?.({ action: "stop" }, w2.stopHere)}>
            {w2.stopHere}
          </Button>
        </div>
      )}
      {staged ? (
        <TypingScope at="007">
          <StageCardView card={staged} live={stageLive} onGuided={onGuided} disabled={!written} steps={bar("900", "below")} />
        </TypingScope>
      ) : showsCard ? (
        <TypingScope at="007">
          <ProposalCard
            proposalId={proposalId}
            onDecide={onGuided ? decide : undefined}
            decidable={buttons.decide}
            steps={bar("900", "footer")}
          />
        </TypingScope>
      ) : (
        bar("008", "below")
      )}
    </div>
  );
}

// « Réanalyser » steps by the card they were pressed on (René logic 2): each reread entry registers itself while
// mounted, and the entry whose card it replaced draws the new proposal in its place. The thread mounts all its entries,
// live and on a reload, so the earlier card always finds the step that replaced it.
const rereads = new Map<number, Step>();
let rereadsShown: ReadonlyMap<number, Step> = new Map();
const rereadListeners = new Set<() => void>();
const NO_REREADS: ReadonlyMap<number, Step> = new Map();

function changeRereads(change: () => void): void {
  change();
  rereadsShown = new Map(rereads);
  rereadListeners.forEach((listener) => listener());
}

function subscribeRereads(listener: () => void): () => void {
  rereadListeners.add(listener);
  return () => rereadListeners.delete(listener);
}

/** The reread steps by the card they replaced; registers `step` when it is one. */
function useRereads(step: Step): ReadonlyMap<number, Step> {
  const from = rereadCard(step);
  useEffect(() => {
    if (from === null) return;
    changeRereads(() => rereads.set(from, step));
    return () => {
      if (rereads.get(from) === step) changeRereads(() => rereads.delete(from));
    };
  }, [from, step]);
  return useSyncExternalStore(subscribeRereads, () => rereadsShown, () => NO_REREADS);
}

/** Whether `Where` says anything: notes, the session's lines, its tally. */
function hasWhere(step: Step, lines: string[]): boolean {
  const view = step.view;
  if (!view) return false;
  const tally = view.status === "done" && (tallyItems(view.tally).length > 0 || passedItems(view.tally).length > 0);
  return notesShown(step).length > 0 || lines.length > 0 || tally;
}

/**
 * The step bar (kit `StepBar`): where the session stands, the dots for the feedback of the queue, « Retour 2 sur 5 », the
 * feedback's key, « Proposition 1 sur 2 », and the session's controls on the right. In the card's footer, or alone below
 * the step when no card shows; nothing at all when there is nothing to place and no control. `at`: its texts' place.
 */
function Progress({
  step,
  at,
  controls,
  placement,
  disabled,
}: {
  step: Step | null;
  at: string;
  controls: StepControl[];
  placement: "footer" | "below";
  disabled: boolean;
}) {
  const w = useT().chat.guided;
  const view = step?.view ?? null;
  const placed = view !== null && view.status !== "done" && (view.progress !== null || view.feedback_id !== null);
  if (!placed && controls.length === 0) return null;
  const progress = placed ? view.progress : null;
  const key = (n: number) => `${at}.${String(n).padStart(3, "0")}`;
  return (
    <StepBar
      placement={placement}
      position={progress && progress.taken > 0 ? { current: progress.taken, total: progress.total } : null}
      progress={progress ? <Typed at={key(0)} text={w.progress(progress.taken, progress.total)} /> : undefined}
      item={placed && view.feedback_id !== null ? <TypedChip at={key(1)} value={{ type: "feedback", id: view.feedback_id }} /> : undefined}
      step={placed && view.steps > 1 && view.step > 0 ? <Typed at={key(2)} text={w.step(view.step, view.steps)} /> : undefined}
      controls={controls}
      labels="icons"
      disabled={disabled}
    />
  );
}

/**
 * Where the session stands after the step: the notes the story did not say, then a pause (with the feedback left after
 * « Arrêter »), a crash, a wait for the model, the end and « Vos décisions » (only the PO's: `tallyItems`), with the
 * cards passed over without them on their own line (`passedItems`). Its place in the queue is the step bar's.
 */
function Where({ step, lines }: { step: Step; lines: string[] }) {
  const t = useT();
  const w = t.chat.guided;
  const view = step.view;
  if (!view) return null;
  if (!hasWhere(step, lines)) return null;
  const notes = notesShown(step);
  const done = view.status === "done";
  const items = done ? tallyItems(view.tally) : [];
  const passed = done ? passedItems(view.tally) : [];
  return (
    <div className="flex flex-col gap-1.5">
      {notes.length > 0 && (
        <ul className="flex flex-col gap-0.5 text-xs text-muted-foreground">
          {notes.map((note, i) => (
            <li key={note}>
              <Typed at={`004.${String(i).padStart(3, "0")}`} text={w.notes[note]} />
            </li>
          ))}
        </ul>
      )}
      {lines.map((line, i) => (
        <p key={i} className={done ? undefined : "text-xs"}>
          <TypedKeys at={`005.${String(i).padStart(3, "0")}`} text={line} />
        </p>
      ))}
      <Tally label={w.tallyLabel} items={items} at="006.000" />
      <Tally label={w.passedLabel} items={passed} at="006.100" />
    </div>
  );
}

/** A label and its counts on one muted line (« Vos décisions  1 appliquée · 2 gardés pour plus tard »). */
function Tally({ label, items, at }: { label: string; items: ReturnType<typeof tallyItems>; at: string }) {
  const w = useT().chat.guided;
  if (items.length === 0) return null;
  const [head, base] = at.split(".");
  const key = (n: number) => `${head}.${String(Number(base) + n).padStart(3, "0")}`;
  return (
    <p className="flex flex-wrap gap-x-2 text-xs text-muted-foreground">
      <span className="font-medium text-foreground">
        <Typed at={key(0)} text={label} />
      </span>
      {items.map(({ outcome, n }, i) => (
        <Num key={outcome}>
          <Typed at={key(i + 1)} text={(i > 0 ? "· " : "") + w.tally[outcome](n)} />
        </Num>
      ))}
    </p>
  );
}

/**
 * A feedback with nothing to propose that may be a compliment. A compliment is said as one, with the customer's account
 * and the key sentence of René's reading (« Super content du serveur MCP »); anything else, « rien à vous proposer ».
 * The step says what it held (`known`); an entry written before rev 2 layer 4a does not, and the feedback's kind
 * decides. Account and quote are read from the API (the reading René just saved), never from the model's words.
 */
function Praise({ line, at }: { line: PraiseLine; at: string }) {
  const t = useT();
  const w = t.chat.guided;
  const feedback = useQuery({ queryKey: ["feedback", line.feedbackId], queryFn: () => api.feedback(line.feedbackId) });
  const f = feedback.data;
  if (!line.known && f?.kind !== "praise") {
    return (
      <p>
        <TypedKeys at={at} text={line.head + w.nothing + line.warned} />
      </p>
    );
  }
  return (
    <p>
      <TypedKeys at={`${at}.000`} text={line.head + w.praise} />
      {f?.account && (
        <>
          {" "}
          <Typed at={`${at}.001`} text={f.account.name} /> <ObjectKey type="account" label={f.account.id} className="text-xs" />{" "}
          <Typed at={`${at}.002`} text={w.happy} />
        </>
      )}
      {f?.key_quote && (
        <>
          {" "}
          <AiText lang="fr">
            <Typed at={`${at}.003`} text={`« ${f.key_quote} »`} />
          </AiText>
        </>
      )}
      {line.warned && <TypedKeys at={`${at}.004`} text={line.warned} />}
    </p>
  );
}
