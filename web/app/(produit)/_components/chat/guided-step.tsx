"use client";

import { useQuery } from "@tanstack/react-query";
import { Pause, Play, SkipForward } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { DecisionAction } from "@/lib/changes";
import { GUIDED_KEY, stepButtons, tallyItems, type GuidedButton, type GuidedStep as Step } from "@/lib/guided";
import type { Dictionary } from "@/lib/i18n/fr";
import { Num } from "../text";
import { ProposalCard } from "./proposal-card";
import { RefChip } from "./refs";

/**
 * Sends the PO's answer as her message (`said`, what the thread shows) with the button code reads
 * (`Message.guided`): the step runs on the session, never through the model.
 */
export type OnGuided = (button: GuidedButton, said: string) => Promise<void>;

type Words = Dictionary["chat"]["guided"];
type Aside = "skip" | "stop" | "resume";

const ASIDE_ICONS = { skip: SkipForward, stop: Pause, resume: Play } as const;

/**
 * A step of « Analyser les retours » in René's chat (TC.37), drawn from its data: what the PO's answer did or why code
 * refused it, « Retour 2 sur 5 » with the feedback's key, its notes, then the proposal (P3's card), a pause or the
 * end. All of it is code's: neutral ink, no model chip; the card keeps René's words violet, as everywhere.
 *
 * The session is the Flux panel's (`GUIDED_KEY`): only an entry that still shows where it stands offers its answers
 * (`stepButtons`); an older one is the thread's memory, its card without buttons.
 */
export function GuidedStep({ step, onGuided }: { step: Step; onGuided?: OnGuided }) {
  const t = useT();
  const c = t.chat.guided;
  const live = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided, enabled: onGuided !== undefined });
  const buttons = onGuided ? stepButtons(step, live.data) : { decide: false, aside: [] };
  const view = step.view;
  const proposalId = view?.proposal_id ?? null;

  const press = (action: Aside) =>
    void onGuided?.({ action, ...(proposalId !== null && action !== "resume" ? { proposal_id: proposalId } : {}) }, c.said[action]);
  const decide = async (action: DecisionAction, title?: string) => {
    if (!onGuided || proposalId === null) return;
    const said = action === "edit" ? c.said.edit(title ?? "") : c.said[action];
    await onGuided({ action, proposal_id: proposalId, ...(action === "edit" ? { title } : {}) }, said);
  };

  const told = refusalLine(step, c) ?? movedLine(step, c);
  return (
    <div className="flex flex-col gap-2 text-sm">
      {told && (
        <p role={step.refused ? "status" : undefined} className={step.refused ? "text-xs text-warn" : "text-xs text-muted-foreground"}>
          {told}
        </p>
      )}
      {view && <Where view={view} />}
      {view && proposalId !== null && (view.status === "waiting" || view.status === "paused") && (
        <ProposalCard proposalId={proposalId} onDecide={onGuided ? decide : undefined} decidable={buttons.decide} />
      )}
      {buttons.aside.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {buttons.aside.map((action) => {
            const Icon = ASIDE_ICONS[action];
            return (
              <Button key={action} size="xs" variant={action === "resume" ? "default" : "outline"} onClick={() => press(action)}>
                <Icon aria-hidden />
                {c.said[action]}
              </Button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** Where the session stands after the step: its place in the queue and the feedback, the notes, a pause, the end. */
function Where({ view }: { view: NonNullable<Step["view"]> }) {
  const t = useT();
  const g = t.flux.guided;
  if (view.status === "done") {
    const read = view.progress !== null && view.progress.total > 0;
    const items = tallyItems(view.tally);
    return (
      <div className="flex flex-col gap-1">
        <p>{read ? g.done : t.chat.guided.nothing}</p>
        {items.length > 0 && (
          <p className="flex flex-wrap gap-x-2 text-xs text-muted-foreground">
            <span className="font-medium text-foreground">{g.tallyLabel}</span>
            {items.map(({ outcome, n }, i) => (
              <Num key={outcome}>
                {i > 0 && "· "}
                {g.tally[outcome](n)}
              </Num>
            ))}
          </p>
        )}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-1.5">
      <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        {view.progress && <Num>{g.progress(view.progress.taken, view.progress.total)}</Num>}
        {view.feedback_id !== null && <RefChip value={{ type: "feedback", id: view.feedback_id }} />}
        {view.steps > 1 && view.step > 0 && <Num>· {g.step(view.step, view.steps)}</Num>}
      </p>
      {view.notes.length > 0 && (
        <ul className="flex flex-col gap-0.5 text-xs text-muted-foreground">
          {view.notes.map((note) => (
            <li key={note}>{g.notes[note]}</li>
          ))}
        </ul>
      )}
      {view.pause && <p className="text-xs">{g.paused[view.pause.reason]}</p>}
    </div>
  );
}

/** Why code refused the step; a title's own problem after it. */
function refusalLine(step: Step, c: Words): string | null {
  if (step.refused === null) return null;
  const why = c.refused[step.refused];
  if (step.refused !== "title" || step.detail === null) return why;
  return `${why} ${c.titleProblems[step.detail] ?? step.detail}`;
}

/** What the PO's answer did; nothing to say for the command, a stop (its pause says it) or « Reprendre ». */
function movedLine(step: Step, c: Words): string | null {
  switch (step.move) {
    case "apply":
    case "edit":
    case "reject":
    case "skip":
      return c.moved[step.move];
    default:
      return null;
  }
}
