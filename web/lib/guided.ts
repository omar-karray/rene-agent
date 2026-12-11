/**
 * « Analyser avec René » (P7, `api/app/analysis/guided/`): the guided analysis as the Flux panel shows it. René reads
 * the unread feedback one by one and proposes where each need goes; each proposal waits for the PO's decision at an
 * `interrupt()`. Code starts it (the panel's button), never the model.
 *
 * Types of `GET /analysis/guided` and the pure rules the panel follows; the calls are in `api.ts`, the hooks in the
 * panel. Types only from elsewhere: `node --test` runs this file as is.
 */

/**
 * `idle`: never started; `waiting`: a proposal on screen; `paused`: stopped, with why; `running`: a step under way;
 * `crashed`: a step died midway (« Reprendre » runs it again); `done`: the queue went through.
 */
export type GuidedStatus = "idle" | "waiting" | "paused" | "running" | "crashed" | "done";
/** `po`: « Arrêter »; `provider`: the model server stopped answering; `quiet`: a breath between feedback. */
export type PauseReason = "po" | "provider" | "quiet";
/** What became of one proposal (`queue.Outcome`). */
/** `done`: the PO made the card's change on a page meanwhile (rev 2, « déjà fait par vous »). */
export type GuidedOutcome = "applied" | "edited" | "rejected" | "stale" | "skipped" | "reread" | "done";
/** What the PO is told of a feedback besides its proposals (`queue.Note`). */
export type GuidedNote = "read_failed" | "kept" | "nothing_to_place" | "flagged" | "flagged_only" | "recovered";
/** The PO's answers: on the card (apply, edit, reject, reread), or beside it (skip, stop). */
export type GuidedAction = "apply" | "edit" | "reject" | "skip" | "reread" | "stop";

export type GuidedProgress = { total: number; taken: number; left: number };
/** A feedback the session took: how many proposals it made, and what else the PO was told. */
export type GuidedSeen = { feedback_id: number; proposals: number; notes: GuidedNote[] };
/** A feedback the session passed over: another person's session held it (`graph.Claimed`). */
export type GuidedClaimed = { feedback_id: number; by: string };

export type GuidedView = {
  status: GuidedStatus;
  /** The new feedback now (never read, or a need undecided): what a new session would queue. */
  unread: number;
  /** The partial feedback now: a need « plus tard », the others decided. */
  partial: number;
  progress: GuidedProgress | null;
  feedback_id: number | null;
  /** The proposal on screen (`waiting`, or `paused` by the PO over one). */
  proposal_id: number | null;
  /** Its place among the current feedback's proposals, from 1; 0 when none is on screen. */
  step: number;
  steps: number;
  notes: GuidedNote[];
  /** « Réanalyser » could not read the feedback again: nothing written, the card on screen still waits. */
  reread_failed: boolean;
  /** The last feedback taken, newest first. */
  seen: GuidedSeen[];
  tally: Partial<Record<GuidedOutcome, number>>;
  /** Passed over in this session: another person was analysing them. */
  claimed: GuidedClaimed[];
  pause: { reason: PauseReason; detail: string | null } | null;
  /** The last step's run (its model calls, in the console). */
  run_id: number | null;
};

export const OUTCOMES: readonly GuidedOutcome[] = [
  "applied",
  "edited",
  "rejected",
  "skipped",
  "stale",
  "reread",
  "done",
];

/** The tally as the panel lists it: the outcomes that happened, in a fixed order. */
export function tallyItems(tally: GuidedView["tally"]): { outcome: GuidedOutcome; n: number }[] {
  return OUTCOMES.map((outcome) => ({ outcome, n: tally[outcome] ?? 0 })).filter((item) => item.n > 0);
}

/**
 * Whether the panel resumes on its own: a `quiet` pause is a breath between steps (a step passes over a few feedback
 * with nothing to propose, then hands back), not the PO's stop. Never when she asked to stop (`halted`).
 */
export function resumesItself(view: GuidedView | undefined, halted: boolean): boolean {
  return view?.status === "paused" && view.pause?.reason === "quiet" && !halted;
}

/** What the panel shows: the intro and « Commencer » (nothing to resume), a proposal, a pause, or the end. */
export function canStart(view: GuidedView): boolean {
  return (view.status === "idle" || view.status === "done") && view.unread > 0;
}

/** The share of the queue taken, 0 to 1, for the progress bar. */
export function progressShare(progress: GuidedProgress | null): number {
  if (!progress || progress.total === 0) return 0;
  return Math.min(1, progress.taken / progress.total);
}

/** The session's query, shared by the Flux panel and the chat (TC.37): one session, whichever way it started. */
export const GUIDED_KEY = ["analysis-guided"] as const;

// ── In René's chat (TC.37, `api/app/assistant/guided/`) ──────────────────────────────────────────────

/** The status a guided step runs under (`status{phase: tool}`, `graph.guide.GUIDED_TOOL`): no tool row, code's step. */
export const GUIDED_TOOL = "guided_analysis";

/** What a guided turn did:`open` is the command `/analyser`; the others are the PO's answers, typed or pressed. */
export type GuidedMove = "open" | GuidedAction | "resume";
/** Why code refused the step (`guided.drive.Refusal`): nothing moved, the session is as the entry shows it. */
export type GuidedRefusal = "not_on_screen" | "nothing_waiting" | "not_paused" | "busy" | "title" | "unavailable";
/** A button of a guided entry, sent with the PO's message (`Message.guided`): code runs that step, not the model. */
export type GuidedButton = { action: GuidedAction | "resume"; proposal_id?: number; title?: string };

/** What the session found, counted by code: feedback taken, their open needs, those joining a request, new requests. */
export type GuidedFound = { feedback: number; needs: number; joins: number; creates: number; flagged?: number[] };
/** A feedback the step read, and what René found in it (`again`: read again after « Réanalyser »). */
export type GuidedTook = {
  feedback_id: number;
  needs: number;
  proposals: number;
  joins: number;
  creates: number;
  /** Its text held an instruction aimed at the AI (rule 11): René says he ignores it. */
  flagged?: boolean;
  again: boolean;
};
/** What the PO's answer did, with the proposal's own words (the need and the request it joined, or the new title). */
export type GuidedAnswered = {
  outcome: GuidedOutcome;
  operation: string | null;
  need: string | null;
  request: string | null;
  title: string | null;
};
/** The step as René tells it (`guided.lines.story`): code's counts, the chat's words. */
export type GuidedStory = {
  answered: GuidedAnswered | null;
  /** A feedback the PO named while a card waited: analysed right after it. */
  queued: number | null;
  took: GuidedTook[];
  /** The card on screen is a further proposal of a feedback already told about. */
  another: boolean;
  found: GuidedFound | null;
};

/** A guided entry's data (`answer.guided`): the move, a refusal and its detail, the story, the session after it. */
export type GuidedStep = {
  move: GuidedMove;
  refused: GuidedRefusal | null;
  /** `title`: the title's problem (`empty`, `too_long`, `unchanged`, `not_editable`); `busy`: the API's reason. */
  detail: string | null;
  /** Absent from entries written before René told his steps. */
  story?: GuidedStory;
  view: Omit<GuidedView, "seen"> | null;
};

/** The feedback René reads right now in a guided step (the chat's live status), for the feedback panel to wait on it. */
export const GUIDED_READING_KEY = ["analysis-guided", "reading"] as const;

/** The answers an entry offers: on its card, and beside it. */
export type StepButtons = { decide: boolean; aside: ("skip" | "stop" | "resume")[] };

/**
 * Whether an entry still shows where the session stands: the same status, feedback, proposal and place in the queue.
 * Only such an entry offers buttons; an older one is the thread's memory (the panel or a later message moved on).
 */
export function isCurrent(step: GuidedStep, live: GuidedView | undefined): boolean {
  const shown = step.view;
  if (!shown || !live) return false;
  return (
    shown.status === live.status &&
    shown.feedback_id === live.feedback_id &&
    shown.proposal_id === live.proposal_id &&
    (shown.progress?.taken ?? null) === (live.progress?.taken ?? null)
  );
}

/** A current entry waiting on a card: the card's answers, « Passer » and « Arrêter »; paused or crashed: « Reprendre ». */
export function stepButtons(step: GuidedStep, live: GuidedView | undefined): StepButtons {
  if (!live || !isCurrent(step, live)) return { decide: false, aside: [] };
  if (live.status === "waiting" && live.proposal_id !== null) return { decide: true, aside: ["skip", "stop"] };
  if (live.status === "paused" || live.status === "crashed") return { decide: false, aside: ["resume"] };
  return { decide: false, aside: [] };
}
