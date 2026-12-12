"use client";

import { useQuery } from "@tanstack/react-query";
import { Pause, Play, SkipForward } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  GUIDED_KEY,
  askChoices,
  askLine,
  askOpen,
  movedLine,
  notesShown,
  refusalLine,
  saidOf,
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
import { ObjectKey } from "@/components/object-key";
import { AiText } from "../ai";
import { Num } from "../text";
import { CleanupStep } from "./cleanup-step";
import { ProposalCard } from "./proposal-card";

import { Typed, TypedChip, TypedKeys, TypingScope, useWritten } from "./typing";

/*
 * Its places, in the order René writes them (typing.tsx; lib/typing.ts `fieldKey`): what the PO's answer did (000), the
 * story (001.n), the question (002), where the session stands (003: the place in the queue; 004.n the notes; 005.n its
 * lines; 006.n the tally), then the card (007). Its answers open once all of it is written.
 */

/**
 * Sends the PO's answer as their message (`said`, what the thread shows) with the button code reads
 * (`Message.guided`): the step runs on the session, never through the model. No button: the words themselves, which
 * code hears as the answer it waits for (a typed « oui », « les nouveaux »).
 */
export type OnGuided = (button: GuidedButton | null, said: string) => Promise<void>;

type Aside = "skip" | "stop" | "resume";

const ASIDE_ICONS = { skip: SkipForward, stop: Pause, resume: Play } as const;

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
 * « Retour 2 sur 5 » with the feedback's key, its notes and where the session stands (a pause and the feedback left, a
 * crash, a wait for the model, the end), then the need's card (P3's card, with Valider · Modifier · Plus tard · Sans
 * suite · Réanalyser) and « Passer » / « Arrêter ». All of it is code's (conversation map §3.10): neutral ink, no model
 * chip; the card keeps René's words violet, as everywhere.
 *
 * Only an entry that still shows where the session stands offers its answers (`stepButtons`, `askOpen`: a question,
 * only while it is the thread's latest entry); an older one is the thread's memory, its card without buttons. « Non »
 * to a question (`dismiss`) moved nothing: its entry says so, and nothing else.
 */
function AnalysisStep({ step, onGuided, latest = true }: { step: Step; onGuided?: OnGuided; latest?: boolean }) {
  const t = useT();
  const w = t.chat.guided;
  const live = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided, enabled: onGuided !== undefined });
  const buttons = onGuided ? stepButtons(step, live.data) : { decide: false, aside: [] };
  const view = step.view;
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
  // René's question about the card on screen (a typed « non »): the card is the entry above, its answers here.
  const showsCard = view !== null && proposalId !== null && (view.status === "waiting" || view.status === "paused");
  // The PO answers what they can read: the buttons wait, calmly disabled, until René has written the step.
  const written = useWritten();
  return (
    <div className="flex flex-col gap-2 text-sm">
      {told && (
        <p
          role={step.refused ? "status" : undefined}
          // « Non »: René's whole answer, said as his lines are; an older entry's move, a quiet note.
          className={step.refused ? "text-xs text-warn" : dismissed ? undefined : "text-xs text-muted-foreground"}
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
        <div className="flex flex-col gap-2">
          <p>
            <TypedKeys at="002" text={askLine(asked, w)} />
          </p>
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
        </div>
      )}
      {/* René asked, or the PO said « Non »: the question is the step, no place in the queue (as the API's text). */}
      {view && !asked && !dismissed && <Where step={step} lines={state} />}
      {showsCard && !asked && !dismissed && (
        <TypingScope at="007">
          <ProposalCard proposalId={proposalId} onDecide={onGuided ? decide : undefined} decidable={buttons.decide} />
        </TypingScope>
      )}
      {buttons.aside.length > 0 && !dismissed && (
        <div className="flex flex-wrap gap-2">
          {buttons.aside.map((action) => {
            const Icon = ASIDE_ICONS[action];
            return (
              <Button
                key={action}
                size="xs"
                variant={action === "resume" ? "default" : "outline"}
                disabled={!written}
                onClick={() => press(action)}
              >
                <Icon aria-hidden />
                {w.said[action]}
              </Button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/**
 * Where the session stands after the step: its place in the queue and the feedback, the notes the story did not say,
 * then a pause (with the feedback left after « Arrêter »), a crash, a wait for the model, the end and its tally.
 */
function Where({ step, lines }: { step: Step; lines: string[] }) {
  const t = useT();
  const w = t.chat.guided;
  const view = step.view;
  if (!view) return null;
  const notes = notesShown(step);
  const items = view.status === "done" ? tallyItems(view.tally) : [];
  const placed = view.status !== "done" && (view.progress !== null || view.feedback_id !== null);
  return (
    <div className="flex flex-col gap-1.5">
      {placed && (
        <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          {view.progress && (
            <Num>
              <Typed at="003.000" text={w.progress(view.progress.taken, view.progress.total)} />
            </Num>
          )}
          {view.feedback_id !== null && <TypedChip at="003.001" value={{ type: "feedback", id: view.feedback_id }} />}
          {view.steps > 1 && view.step > 0 && (
            <Num>
              <Typed at="003.002" text={`· ${w.step(view.step, view.steps)}`} />
            </Num>
          )}
        </p>
      )}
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
        <p key={i} className={view.status === "done" ? undefined : "text-xs"}>
          <TypedKeys at={`005.${String(i).padStart(3, "0")}`} text={line} />
        </p>
      ))}
      {items.length > 0 && (
        <p className="flex flex-wrap gap-x-2 text-xs text-muted-foreground">
          <span className="font-medium text-foreground">
            <Typed at="006.000" text={w.tallyLabel} />
          </span>
          {items.map(({ outcome, n }, i) => (
            <Num key={outcome}>
              <Typed at={`006.${String(i + 1).padStart(3, "0")}`} text={(i > 0 ? "· " : "") + w.tally[outcome](n)} />
            </Num>
          ))}
        </p>
      )}
    </div>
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
