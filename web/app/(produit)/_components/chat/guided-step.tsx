"use client";

import { useQuery } from "@tanstack/react-query";
import { Pause, Play, SkipForward } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { DecisionAction } from "@/lib/changes";
import {
  GUIDED_KEY,
  stepButtons,
  tallyItems,
  type GuidedButton,
  type GuidedStep as Step,
  type GuidedStory,
} from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import type { Dictionary } from "@/lib/i18n/fr";
import { ObjectKey } from "@/components/object-key";
import { AiText } from "../ai";
import { Num } from "../text";
import { ProposalCard } from "./proposal-card";
import { KeyedText, RefChip } from "./refs";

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

  const reread = async () => {
    if (!onGuided || proposalId === null) return;
    await onGuided({ action: "reread", proposal_id: proposalId }, c.said.reread);
  };

  // René tells the step (what the answer did, what he read and found); older entries have no story: the moved line.
  const story = step.story && !step.refused ? storyLines(step.story, view?.feedback_id ?? null, t) : null;
  const told = refusalLine(step, c) ?? (story ? null : movedLine(step, c));
  return (
    <div className="flex flex-col gap-2 text-sm">
      {told && (
        <p role={step.refused ? "status" : undefined} className={step.refused ? "text-xs text-warn" : "text-xs text-muted-foreground"}>
          {told}
        </p>
      )}
      {story && story.length > 0 && (
        <div className="flex flex-col gap-1">
          {story.map((line, i) =>
            typeof line === "string" ? (
              <p key={i}>
                <KeyedText text={line} />
              </p>
            ) : (
              <NothingToPlace key={i} head={line.head} feedbackId={line.feedbackId} warned={line.warned} />
            ),
          )}
        </div>
      )}
      {view && <Where view={view} />}
      {view && proposalId !== null && (view.status === "waiting" || view.status === "paused") && (
        <ProposalCard
          proposalId={proposalId}
          onDecide={onGuided ? decide : undefined}
          onReread={onGuided ? reread : undefined}
          decidable={buttons.decide}
        />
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

/**
 * René's story of a step, in the UI's words from code's data (`guided.lines.story`): what the answer did, a feedback
 * named behind the card, each feedback read and what he found, another proposal of the same feedback, the totals.
 */
type StoryLine = string | { head: string; feedbackId: number; warned: string };

function storyLines(story: GuidedStory, current: number | null, t: Dictionary): StoryLine[] {
  const s = t.flux.guided.story;
  const fb = (id: number) => formatKey("feedback", id);
  const lines: StoryLine[] = [];
  const a = story.answered;
  if (a) {
    const applied = a.outcome === "applied" || a.outcome === "edited";
    const moved = t.chat.guided.moved;
    if (applied && a.operation === "place" && a.need && a.request) lines.push(s.placed(a.need, a.request));
    else if (applied && a.operation === "create" && a.title) lines.push(s.created(a.title, a.outcome === "edited"));
    else if (a.outcome === "reread") lines.push(s.reread);
    else if (a.outcome === "rejected") lines.push(moved.reject);
    else if (a.outcome === "skipped") lines.push(moved.skip);
    else if (a.outcome === "stale") lines.push(t.changes.proposal.staleChange);
    else if (a.outcome === "done") lines.push(t.changes.proposal.done);
    else lines.push(a.outcome === "edited" ? moved.edit : moved.apply);
  }
  if (story.queued !== null && current !== null) lines.push(s.queued(fb(current), fb(story.queued)));
  story.took.forEach((took, i) => {
    const following = i > 0 || (a !== null && !took.again);
    const head = `${following ? `${s.following} ` : ""}${s.took(fb(took.feedback_id), took.again)} : `;
    const warned = took.flagged ? ` ${s.flaggedNow}` : "";
    if (took.needs === 0 || took.proposals === 0) lines.push({ head, feedbackId: took.feedback_id, warned });
    else lines.push(head + s.found(took.needs) + (took.proposals > 1 ? ` ${s.first}` : "") + warned);
  });
  if (story.another) lines.push(s.another);
  if (story.found && story.found.feedback > 0) lines.push(s.total(story.found));
  const flagged = story.found?.flagged ?? [];
  if (flagged.length > 0) lines.push(s.flaggedEnd(flagged.map(fb).join(", "), flagged.length));
  return lines;
}

/**
 * A feedback with nothing to propose. A compliment is said as one, with the customer's account and the key sentence
 * of René's reading (« Super content du serveur MCP »); anything else, « rien à vous proposer ». The feedback is read
 * from the API (its kind, key quote and account: the reading René just saved), never from the model's words.
 */
function NothingToPlace({ head, feedbackId, warned }: { head: string; feedbackId: number; warned: string }) {
  const t = useT();
  const s = t.flux.guided.story;
  const feedback = useQuery({ queryKey: ["feedback", feedbackId], queryFn: () => api.feedback(feedbackId) });
  const f = feedback.data;
  if (f?.kind !== "praise") {
    return (
      <p>
        <KeyedText text={head + s.nothing + warned} />
      </p>
    );
  }
  return (
    <p>
      <KeyedText text={head + s.praise} />
      {f.account && (
        <>
          {" "}
          {f.account.name} <ObjectKey type="account" label={f.account.id} className="text-xs" /> {s.happy}
        </>
      )}
      {f.key_quote && (
        <>
          {" "}
          <AiText lang="fr">« {f.key_quote} »</AiText>
        </>
      )}
    </p>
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
