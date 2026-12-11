/**
 * « Analyser avec René » (P7, `api/app/analysis/guided/`): the guided analysis. René reads the unread feedback one by
 * one and proposes where each need goes; each proposal waits for the PO's decision at an `interrupt()`. Code starts it
 * (`/analyser` in the chat), never the model.
 *
 * Types of `GET /analysis/guided` and of a guided chat step (`guided.lines.payload`), and the pure rules the chat
 * follows: which answers an entry offers, and every line René says of a step (conversation map §3.10), worded through
 * `GuidedWords` (`lib/i18n/guided-fr.ts`, `guided-en.ts`). `node --test` runs this file as is: its imports name their
 * files whole, or are types.
 */
import type { NeedKind } from "./changes";
import { formatKey } from "./keys.ts"; // with its extension: `node --test` loads it

/**
 * `idle`: never started; `waiting`: a proposal on screen; `paused`: stopped, with why; `running`: a step under way;
 * `crashed`: a step died midway (« Reprendre » runs it again); `done`: the queue went through.
 */
export type GuidedStatus = "idle" | "waiting" | "paused" | "running" | "crashed" | "done";
/** `po`: « Arrêter »; `provider`: the model server stopped answering; `quiet`: a breath between feedback. */
export type PauseReason = "po" | "provider" | "quiet";
/**
 * What became of one proposal (`queue.Outcome`). `done`: the PO made the card's change on a page meanwhile (« déjà fait
 * par vous »). Rev 2 layer 4a: `later` (« Plus tard »), `excluded` (« Sans suite »), `replaced` (René's own card for
 * that need closed it, « remplacée »).
 */
export type GuidedOutcome =
  | "applied"
  | "edited"
  | "rejected"
  | "stale"
  | "skipped"
  | "reread"
  | "done"
  | "later"
  | "excluded"
  | "replaced";
/** What the PO is told of a feedback besides its proposals (`queue.Note`). */
export type GuidedNote = "read_failed" | "kept" | "nothing_to_place" | "flagged" | "flagged_only" | "recovered";
/**
 * The PO's answers (`graph.Action`): on the card (apply, edit: a new request's title; later, excluded: the need set
 * aside; edit_need: the need's own words, LN.4; reread), or beside it (skip, stop). `reject` (« Ignorer ») is gone from
 * the card: a card parked before rev 2 still resumes with it.
 */
export type GuidedAction =
  | "apply"
  | "edit"
  | "reject"
  | "skip"
  | "reread"
  | "stop"
  | "later"
  | "excluded"
  | "edit_need";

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
  /** `running`, and waiting for the model another person's step holds (rev 2 layer 4a; absent from older entries). */
  waiting_model?: boolean;
};

export const OUTCOMES: readonly GuidedOutcome[] = [
  "applied",
  "edited",
  "rejected",
  "skipped",
  "stale",
  "reread",
  "done",
  "later",
  "excluded",
  "replaced",
];

/** The tally as the chat lists it: the outcomes that happened, in a fixed order. */
export function tallyItems(tally: GuidedView["tally"]): { outcome: GuidedOutcome; n: number }[] {
  return OUTCOMES.map((outcome) => ({ outcome, n: tally[outcome] ?? 0 })).filter((item) => item.n > 0);
}

/**
 * Whether a session resumes on its own: a `quiet` pause is a breath between steps (a step passes over a few feedback
 * with nothing to propose, then hands back), not the PO's stop. Never when they asked to stop (`halted`).
 */
export function resumesItself(view: GuidedView | undefined, halted: boolean): boolean {
  return view?.status === "paused" && view.pause?.reason === "quiet" && !halted;
}

/** Whether a new session can start: none waits, and something is unread. */
export function canStart(view: GuidedView): boolean {
  return (view.status === "idle" || view.status === "done") && view.unread > 0;
}

/** The share of the queue taken, 0 to 1, for a progress bar. */
export function progressShare(progress: GuidedProgress | null): number {
  if (!progress || progress.total === 0) return 0;
  return Math.min(1, progress.taken / progress.total);
}

/** The session's query, shared by every screen that shows it (TC.37): one session, whichever way it started. */
export const GUIDED_KEY = ["analysis-guided"] as const;

// ── In René's chat (TC.37, `api/app/assistant/guided/`) ──────────────────────────────────────────────

/** The status a guided step runs under (`status{phase: tool}`, `graph.guide.GUIDED_TOOL`): no tool row, code's step. */
export const GUIDED_TOOL = "guided_analysis";

/** What a guided turn did: `open` is the command `/analyser`; the others are the PO's answers, typed or pressed. */
export type GuidedMove = "open" | GuidedAction | "resume";
/**
 * Why code refused the step (`guided.drive.Refusal`): nothing moved, the session is as the entry shows it. Rev 2 layer
 * 4a, about the feedback the PO named (`GuidedStep.feedback_ids`): `claimed` (another person analyses it), `not_found`,
 * `hors_analyse` (the PO took it out of the analysis).
 */
export type GuidedRefusal =
  | "not_on_screen"
  | "nothing_waiting"
  | "not_paused"
  | "busy"
  | "title"
  | "unavailable"
  | "claimed"
  | "not_found"
  | "hors_analyse";
/** The refusals about named feedback: their line names them. */
export type NamedRefusal = Extract<GuidedRefusal, "claimed" | "not_found" | "hors_analyse">;
const NAMED_REFUSALS: readonly GuidedRefusal[] = ["claimed", "not_found", "hors_analyse"];

/**
 * A button of a guided entry, sent with the PO's message (`Message.guided`): code runs that step, not the model.
 * `title` with `edit` only; `statement` and / or `kind` with `edit_need` only (« Modifier le besoin », LN.4).
 */
export type GuidedButton = {
  action: GuidedAction | "resume";
  proposal_id?: number;
  title?: string;
  statement?: string;
  kind?: NeedKind;
};

/** The answers a guided card gives (the proposal it answers is the entry's). */
export type CardAnswer =
  | { action: "apply" | "later" | "excluded" | "reread" }
  | { action: "edit"; title: string }
  | { action: "edit_need"; statement?: string; kind?: NeedKind };

/** What a feedback taken held (`queue.Held`): needs, one of them a bug, praise, nothing, or orders aimed at René. */
export type GuidedHeld = "need" | "bug" | "compliment" | "question" | "flagged";

/** What the session found, counted by code: feedback taken, their open needs, those joining a request, new requests. */
export type GuidedFound = { feedback: number; needs: number; joins: number; creates: number; flagged?: number[] };
/** A feedback the step read, and what René found in it (`again`: read again after « Réanalyser »). */
export type GuidedTook = {
  feedback_id: number;
  /** What it held (rev 2 layer 4a; absent from older entries). */
  kind?: GuidedHeld;
  needs: number;
  proposals: number;
  joins: number;
  creates: number;
  /** Its text held an instruction aimed at the AI (rule 11): René says he ignores it. */
  flagged?: boolean;
  /** Its reading failed twice: it stays new, nothing is lost (rev 2 layer 4a). */
  read_failed?: boolean;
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

/**
 * What René asked instead of moving (`guided.drive.Asked`), the PO's next answer taking it: `ask_scope`, a bare
 * `/analyser` with new and partial feedback both waiting (`new`, `partial`: code's lists, oldest first);
 * `ask_reanalyse`, feedback already analysed (`feedback_ids`), or « Réanalyser » on a need the PO validated (`need`);
 * `ask_aside`, a typed « non » on the card `proposal_id`.
 */
export type GuidedAsk = "ask_scope" | "ask_reanalyse" | "ask_aside";
export type GuidedAsked = {
  kind: GuidedAsk;
  new: number[];
  partial: number[];
  feedback_ids: number[];
  need: string | null;
  proposal_id: number | null;
};

/** A guided entry's data (`answer.guided`): the move, a refusal and its detail, the story, the session after it. */
export type GuidedStep = {
  move: GuidedMove;
  refused: GuidedRefusal | null;
  /** `title`: the title's problem (`empty`, `too_long`, `unchanged`, `not_editable`); `busy`: the API's reason. */
  detail: string | null;
  /** The named feedback a refusal is about (rev 2 layer 4a; absent from older entries). */
  feedback_ids?: number[];
  /** Absent from entries written before René told his steps. */
  story?: GuidedStory;
  /** What René asked and waits for (rev 2 layer 4a). */
  asked?: GuidedAsked | null;
  /** The feedback left in the queue, the one on screen included (code's count); null once done (rev 2 layer 4a). */
  remaining?: number | null;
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
  // René's question about the card (a typed « non »): its two answers stand for the card's, under the card above.
  if (step.asked?.kind === "ask_aside") return { decide: false, aside: [] };
  if (live.status === "waiting" && live.proposal_id !== null) return { decide: true, aside: ["skip", "stop"] };
  if (live.status === "paused" || live.status === "crashed") return { decide: false, aside: ["resume"] };
  return { decide: false, aside: [] };
}

// ── René's words for a step (conversation map §3.10): code's data, the dictionaries' words ─────────────

/**
 * Every line a guided step says, per language (`lib/i18n/guided-fr.ts`, `guided-en.ts`). The functions take code's
 * keys and counts; the words are fixed (§3.10, copied verbatim in French).
 */
export type GuidedWords = {
  /** What the PO's message shows when they press a button (code reads the button, or the typed answer, not these). */
  said: {
    apply: string;
    edit: (title: string) => string;
    edit_need: (statement: string | null, kind: string | null) => string;
    reject: string;
    reread: string;
    later: string;
    excluded: string;
    skip: string;
    stop: string;
    resume: string;
    /** René's questions answered by a typed word code hears (« oui », « les nouveaux »…). */
    yes: string;
    no: string;
    scopeNew: string;
    scopePartial: string;
  };
  /** The ask buttons' labels, with code's counts. */
  choices: { scopeNew: (n: number) => string; scopePartial: (p: number) => string };
  /** A need's kind, as « Modifier le besoin » says it. */
  kinds: Record<NeedKind, string>;
  refused: Record<Exclude<GuidedRefusal, NamedRefusal>, string>;
  /** The refusals about named feedback: their keys joined (`keys`), and how many. */
  refusedAbout: Record<NamedRefusal, (keys: string, n: number) => string>;
  /** A refused title's problem, by the API's code (any other code is shown as it is). */
  titleProblems: Record<string, string>;
  answered: {
    placed: (need: string, request: string) => string;
    created: (title: string, edited: boolean) => string;
    applied: string;
    edited: string;
    rejected: string;
    /** « Passer »: the feedback's remaining needs kept for later; `left` null when code did not count them. */
    skipped: (left: number | null) => string;
    stale: string;
    done: string;
    reread: (key: string) => string;
    later: string;
    excluded: string;
    replaced: string;
  };
  queued: (waiting: string, named: string) => string;
  following: string;
  /** « J'ai analysé FB-n : {what} » (`again`: « J'ai relu »). */
  took: (key: string, again: boolean, what: string) => string;
  found: (needs: number) => string;
  bug: (needs: number) => string;
  first: string;
  nothing: string;
  praise: string;
  happy: string;
  flaggedNow: string;
  readFailed: (key: string) => string;
  another: string;
  claimed: (key: string) => string;
  total: (found: GuidedFound) => string;
  /** The end: of the needs found, those kept for later and those classed « sans suite ». */
  aside: (later: number, excluded: number) => string;
  flaggedEnd: (keys: string, n: number) => string;
  done: string;
  nothingLeft: string;
  progress: (taken: number, total: number) => string;
  step: (step: number, steps: number) => string;
  notes: Record<GuidedNote, string>;
  paused: Record<PauseReason, string>;
  remaining: (left: number) => string;
  crashed: (key: string | null) => string;
  waitingModel: string;
  rereadFailed: (key: string, reason: string | null) => string;
  ask: {
    scope: (n: number, p: number, keys: string) => string;
    reanalyse: (keys: string, n: number) => string;
    reanalyseNeed: (need: string, key: string) => string;
    aside: string;
  };
  tally: Record<GuidedOutcome, (n: number) => string>;
  tallyLabel: string;
  /** Keys joined as a sentence says them: « FB-1 et FB-2 », « FB-1, FB-2 et FB-3 ». */
  keys: (keys: string[]) => string;
};

const fb = (id: number) => formatKey("feedback", id);
const ASK_LISTED = 3; // the keys an ask lists, then « … »

/** What the PO's message shows for a card's answer. */
export function saidOf(answer: CardAnswer, w: GuidedWords): string {
  switch (answer.action) {
    case "edit":
      return w.said.edit(answer.title);
    case "edit_need":
      return w.said.edit_need(answer.statement ?? null, answer.kind ? w.kinds[answer.kind] : null);
    default:
      return w.said[answer.action];
  }
}

/** Why code refused the step, with the named feedback it is about; a title's own problem after it. */
export function refusalLine(step: GuidedStep, w: GuidedWords): string | null {
  const refused = step.refused;
  if (refused === null) return null;
  if (NAMED_REFUSALS.includes(refused)) {
    const ids = step.feedback_ids ?? [];
    return w.refusedAbout[refused as NamedRefusal](w.keys(ids.map(fb)), ids.length);
  }
  const why = w.refused[refused as Exclude<GuidedRefusal, NamedRefusal>];
  if (refused !== "title" || step.detail === null) return why;
  return `${why} ${w.titleProblems[step.detail] ?? step.detail}`;
}

/** A compliment René read: the chat completes it with the account and the key sentence of its reading (the API's). */
export type PraiseLine = { praise: true; head: string; feedbackId: number; warned: string; known: boolean };
/** A line of the story: words, or a compliment to complete (`known`: the step said so; else, an older entry, maybe). */
export type StoryLine = string | PraiseLine;

/** What the PO's answer did, in René's words; null when the step says it otherwise. */
function answeredLine(step: GuidedStep, w: GuidedWords): string | null {
  const a = step.story?.answered;
  if (!a) return null;
  const applied = a.outcome === "applied" || a.outcome === "edited";
  if (applied && a.operation === "place" && a.need && a.request) return w.answered.placed(a.need, a.request);
  if (applied && a.operation === "create" && a.title) return w.answered.created(a.title, a.outcome === "edited");
  switch (a.outcome) {
    case "reread": {
      const again = step.story?.took.find((took) => took.again)?.feedback_id ?? step.view?.feedback_id ?? null;
      return again === null ? null : w.answered.reread(fb(again));
    }
    case "skipped":
      return w.answered.skipped(null);
    case "rejected":
      // « Modifier le besoin » closes the card unapplied: the reworded need's card that follows says it.
      return step.move === "edit_need" ? null : w.answered.rejected;
    default:
      return w.answered[a.outcome];
  }
}

/** A feedback the step read: what René found in it, as he says it when he takes it (§3.10 B). */
function tookLine(took: GuidedTook, following: boolean, w: GuidedWords): StoryLine {
  const key = fb(took.feedback_id);
  const lead = following ? `${w.following} ` : "";
  if (took.read_failed) return lead + w.readFailed(key);
  const warned = took.flagged || took.kind === "flagged" ? ` ${w.flaggedNow}` : "";
  const nothing = took.needs === 0 || took.proposals === 0;
  if (nothing && (took.kind === undefined || took.kind === "compliment")) {
    return { praise: true, head: lead + w.took(key, took.again, ""), feedbackId: took.feedback_id, warned, known: took.kind === "compliment" };
  }
  if (nothing) return lead + w.took(key, took.again, w.nothing) + warned;
  const found = took.kind === "bug" ? w.bug(took.needs) : w.found(took.needs);
  return lead + w.took(key, took.again, found + (took.proposals > 1 ? ` ${w.first}` : "")) + warned;
}

/**
 * René's story of a step (§3.10), from code's data (`guided.lines.story`): what the answer did, a feedback named behind
 * the card, the feedback passed over for another person, each feedback read and what he found, another proposal of the
 * same feedback, and at the end what the session found, what it set aside and the feedback that held orders.
 */
export function storyLines(step: GuidedStep, w: GuidedWords): StoryLine[] {
  const story = step.story;
  if (!story || step.refused !== null) return [];
  const lines: StoryLine[] = [];
  const answered = answeredLine(step, w);
  if (answered) lines.push(answered);
  const current = step.view?.feedback_id ?? null;
  if (story.queued !== null && current !== null) lines.push(w.queued(fb(current), fb(story.queued)));
  // Passed over because another person's session held them: said when the session starts.
  if (step.move === "open") for (const c of step.view?.claimed ?? []) lines.push(w.claimed(fb(c.feedback_id)));
  story.took.forEach((took, i) => {
    lines.push(tookLine(took, i > 0 || (story.answered !== null && !took.again), w));
  });
  if (story.another) lines.push(w.another);
  const found = story.found;
  if (found && found.feedback > 0) {
    lines.push(w.total(found));
    const tally = step.view?.tally ?? {};
    const later = tally.later ?? 0;
    const excluded = tally.excluded ?? 0;
    if (found.needs > 0 && later + excluded > 0) lines.push(w.aside(later, excluded));
  }
  const flagged = found?.flagged ?? [];
  if (flagged.length > 0) lines.push(w.flaggedEnd(flagged.map(fb).join(", "), flagged.length));
  return lines;
}

/** What the PO's answer did, for an entry written before René told his steps (no story). */
export function movedLine(step: GuidedStep, w: GuidedWords): string | null {
  if (step.story || step.refused !== null) return null;
  switch (step.move) {
    case "apply":
      return w.answered.applied;
    case "edit":
      return w.answered.edited;
    case "reject":
      return w.answered.rejected;
    case "skip":
      return w.answered.skipped(null);
    default:
      return null;
  }
}

/**
 * Where the session stands after the step, besides the queue's place and the notes: a pause (with the feedback left,
 * after « Arrêter »), a crash, a wait for the model another person's step holds, a reread that failed, the end.
 */
export function stateLines(step: GuidedStep, w: GuidedWords): string[] {
  const view = step.view;
  if (!view) return [];
  const key = view.feedback_id === null ? null : fb(view.feedback_id);
  const lines: string[] = [];
  if (view.reread_failed && key) lines.push(w.rereadFailed(key, step.move === "reread" ? step.detail : null));
  if (view.status === "paused" && view.pause) {
    lines.push(w.paused[view.pause.reason]);
    if (view.pause.reason === "po" && step.remaining != null) lines.push(w.remaining(step.remaining));
  }
  if (view.status === "crashed") lines.push(w.crashed(key));
  if (view.status === "running" && view.waiting_model) lines.push(w.waitingModel);
  if (view.status === "done") lines.push(view.progress !== null && view.progress.total > 0 ? w.done : w.nothingLeft);
  return lines;
}

/** The notes the chat lists under the queue's place: those the story did not already say. */
export function notesShown(step: GuidedStep): GuidedNote[] {
  const view = step.view;
  if (!view || view.status === "done") return [];
  const failed = step.story?.took.some((took) => took.read_failed) ?? false;
  return view.notes.filter((note) => !(note === "read_failed" && failed));
}

/** An ask's answer: its label, what the PO's message shows, and the button code reads (none: code hears the words). */
export type AskChoice = { id: string; label: string; said: string; button: GuidedButton | null };

/** René's question (§3.10 A, C, H), with code's counts and lists. */
export function askLine(asked: GuidedAsked, w: GuidedWords): string {
  switch (asked.kind) {
    case "ask_scope": {
      const listed = asked.partial.slice(0, ASK_LISTED).map(fb).join(", ");
      const more = asked.partial.length > ASK_LISTED ? "…" : "";
      return w.ask.scope(asked.new.length, asked.partial.length, listed + more);
    }
    case "ask_reanalyse": {
      const ids = asked.feedback_ids;
      if (asked.need !== null && ids.length > 0) return w.ask.reanalyseNeed(asked.need, fb(ids[0]));
      return w.ask.reanalyse(w.keys(ids.map(fb)), ids.length);
    }
    case "ask_aside":
      return w.ask.aside;
  }
}

/** The answers René's question offers: two choices each. */
export function askChoices(asked: GuidedAsked, w: GuidedWords): AskChoice[] {
  switch (asked.kind) {
    case "ask_scope":
      return [
        { id: "new", label: w.choices.scopeNew(asked.new.length), said: w.said.scopeNew, button: null },
        { id: "partial", label: w.choices.scopePartial(asked.partial.length), said: w.said.scopePartial, button: null },
      ];
    case "ask_reanalyse":
      return [
        { id: "yes", label: w.said.yes, said: w.said.yes, button: null },
        { id: "no", label: w.said.no, said: w.said.no, button: null },
      ];
    case "ask_aside": {
      const card = asked.proposal_id === null ? {} : { proposal_id: asked.proposal_id };
      return [
        { id: "later", label: w.said.later, said: w.said.later, button: { action: "later", ...card } },
        { id: "excluded", label: w.said.excluded, said: w.said.excluded, button: { action: "excluded", ...card } },
      ];
    }
  }
}

/**
 * Whether René's question still waits: the entry shows where the session stands (an ask with no session here: always),
 * and a question about a card, while that card is still the one on screen.
 */
export function askOpen(step: GuidedStep, live: GuidedView | undefined): boolean {
  const asked = step.asked;
  if (!asked || step.refused !== null) return false;
  if (step.view !== null && !isCurrent(step, live)) return false;
  if (asked.kind === "ask_aside") return live?.status === "waiting" && live.proposal_id === asked.proposal_id;
  return true;
}
