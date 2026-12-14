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
import type { CleanupStep } from "./cleanup";
import { formatKey } from "./keys.ts"; // with its extension: `node --test` loads it

/**
 * `idle`: never started; `waiting`: a proposal on screen; `paused`: stopped, with why; `running`: a step under way;
 * `crashed`: a step died midway (« Reprendre » runs it again); `done`: the queue went through.
 */
export type GuidedStatus = "idle" | "waiting" | "paused" | "running" | "crashed" | "done";
/**
 * `po`: « Arrêter »; `provider`: the model server stopped answering; `quiet`: a breath between feedback; `between` (the
 * two-step analysis, ADR-127): a feedback's routes applied, the end line read before « Retour suivant ».
 */
export type PauseReason = "po" | "provider" | "quiet" | "between";

// ── The two-step analysis (ADR-127, `analysis/guided/routing.py`) ─────────────────────────────────────

/** The step's card on screen: a feedback's needs (step 1), or where each goes (step 2). */
export type GuidedStage = "needs" | "routes";
/** The PO's answers to a step's card (`graph.StageAction`). */
export type StageAction = "validate" | "later" | "reread" | "exclude" | "route" | "stop";
/**
 * Where a need goes: a saved request, a new one, nowhere for now (« Plus tard »), « Sans suite », or no request
 * because the documentation answers it (`answered`: « Déjà possible », « Déjà livré »; « Valider » writes nothing).
 */
export type RouteTo = "request" | "new" | "later" | "excluded" | "answered";
/** The verdicts the documentation answers (`vocabulary.DOCUMENTED`): what an `answered` route says. */
export type Documented = "exists" | "shipped";
/** Why René kept a need « plus tard » himself: no request close and none written, or its feedback is flagged. */
export type AsideWhy = "no_request" | "flagged";
export type Route = {
  to: RouteTo;
  request: number | null;
  kind: NeedKind | null;
  title: string | null;
  /** René's written request it shares with other needs of the feedback (`drafted[i]`); null: the PO's own. */
  draft: number | null;
  theme: number | null;
  why: AsideWhy | null;
  /** `answered` only: the grounding verdict that answers it (absent from older entries). */
  resolution?: Documented | null;
};
/** One need's line on the routes card: René's route (`suggested`), the PO's (`chosen`), the nearest saved request. */
export type NeedRoute = {
  need: number;
  /** Its number in the reading, from 1. */
  n: number;
  near: number | null;
  suggested: Route;
  chosen: Route | null;
  /** René's sentence on why (one, his); null: not written. */
  why: string | null;
};
/** A request René wrote for some of the feedback's needs. */
export type Drafted = { kind: NeedKind; title: string; description: string; needs: number[]; recovered: boolean };
/** The PO's route for one need (the routes card, or the panel). */
export type RouteChoice = { need: number; to: RouteTo; request?: number; kind?: NeedKind; title?: string; theme?: number };
/** The PO's answer to a step's card, from the panel (`POST /analysis/guided/decision`). */
export type StageAnswer = { feedback_id: number; stage: GuidedStage; action: StageAction; route?: RouteChoice };
/** One need's route as « Valider » left it (`decisions.Routed`). */
export type Routed = {
  need: number;
  n: number;
  to: RouteTo;
  request: number | null;
  opened: boolean;
  by: "rene" | "po";
  /** False: the need had moved meanwhile, nothing applied. */
  done: boolean;
  /** `answered` only: the verdict that answers it (« reste sans demande : déjà possible »). */
  resolution?: Documented | null;
};

/**
 * Where a need on the routes card went since René proposed (owner, 2026-12-14: the card holds his proposal, the need's
 * place is read from the database, the panel's own read): placed in a request, or « sans suite », on a page or by
 * anyone; gone (removed or merged). « Valider » leaves such a need as it is (`decisions.apply_routes`: not in play, its
 * route not applied): the card says so and offers no choice for it. Null: still in play (open, or « plus tard »).
 */
export type MovedSince = { to: "request"; request: number } | { to: "excluded" } | { to: "gone" };

export function movedSince(need: { request_id: number | null; aside?: { choice: "later" | "excluded" } | null } | undefined): MovedSince | null {
  if (need === undefined) return { to: "gone" };
  if (need.request_id !== null) return { to: "request", request: need.request_id };
  if (need.aside?.choice === "excluded") return { to: "excluded" };
  return null;
}

/** The route « Valider » applies for a need: the PO's when they chose one, else René's. */
export function finalRoute(route: NeedRoute): Route {
  return route.chosen ?? route.suggested;
}

/**
 * How a feedback's routes ended (« 3 besoins · 2 rangés · 1 plus tard · 1 déjà couvert »): only the routes that went
 * through; `answered`, the needs the documentation answers (nothing written for them).
 */
export function routedCounts(routed: readonly Routed[]): {
  placed: number;
  later: number;
  excluded: number;
  answered: number;
  stale: number;
} {
  const done = routed.filter((r) => r.done);
  return {
    placed: done.filter((r) => r.to === "request" || r.to === "new").length,
    later: done.filter((r) => r.to === "later").length,
    excluded: done.filter((r) => r.to === "excluded").length,
    answered: done.filter((r) => r.to === "answered").length,
    stale: routed.length - done.length,
  };
}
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
/**
 * What the PO is told of a feedback besides its proposals (`queue.Note`); `settled_meanwhile` (ADR-127): its needs
 * were all placed or set aside on a page while step 1 waited, step 2 had nothing to route.
 */
export type GuidedNote =
  | "read_failed"
  | "kept"
  | "nothing_to_place"
  | "flagged"
  | "flagged_only"
  | "recovered"
  | "settled_meanwhile";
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
  /** The needs the last answer set aside (« Plus tard », « Sans suite », « Passer »; rev 2 layer 4a). */
  aside?: number;
  /** The last decision was another person's: nothing was applied by this one (rev 2 layer 4a). */
  by_other?: boolean;
  /** The two-step analysis (ADR-127): the step's card on screen; null: a proposal's, or none. */
  stage?: GuidedStage | null;
  /** The routes card's lines and René's drafts (`stage` `routes`). */
  routes?: NeedRoute[];
  drafted?: Drafted[];
  /** The feedback « Retour suivant » takes next; null: none left. */
  next_feedback?: number | null;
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

/**
 * The outcomes code counts without the PO deciding the card (owner's check, 2026-12-12): `stale`, a card passed over
 * because the analysis changed under it or another person took its feedback; `replaced`, a card René's own replaced,
 * counted beside the PO's answer to his (one click, two counts). Neither is one of « Vos décisions ».
 */
const PASSED: readonly GuidedOutcome[] = ["stale", "replaced"];

type TallyItem = { outcome: GuidedOutcome; n: number };

const items = (tally: GuidedView["tally"], kept: (outcome: GuidedOutcome) => boolean): TallyItem[] =>
  OUTCOMES.filter(kept)
    .map((outcome) => ({ outcome, n: tally[outcome] ?? 0 }))
    .filter((item) => item.n > 0);

/** « Vos décisions » as the chat lists it: what the PO decided (here, on the Flux panel, or on a page), in a fixed order. */
export function tallyItems(tally: GuidedView["tally"]): TallyItem[] {
  return items(tally, (outcome) => !PASSED.includes(outcome));
}

/**
 * The cards passed over without the PO's decision, said on their own line (« Sans votre décision : 1 périmée »). A
 * « remplacée » is not said: the PO's answer to René's card is counted in their decisions already.
 */
export function passedItems(tally: GuidedView["tally"]): TallyItem[] {
  return items(tally, (outcome) => outcome === "stale");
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

/**
 * What the chat is sent to start the guided analysis on some feedback (their keys, space-separated): the skill's
 * command. With no session, one starts on them; while one runs, they join its queue (`analysis/guided/queue.py`,
 * `arrivals`): nothing waits. The feed's « Analyser » and the panel's button send it; a PO may type it too.
 */
export function analyseCommand(feedbackKeys: string): string {
  return `/analyser ${feedbackKeys}`;
}

/**
 * What a guided turn did: `open` is the command `/analyser` (or an answer to René's question at a start); `dismiss`,
 * « Non » to that question (nothing moves); the others are the PO's answers, typed or pressed.
 */
export type GuidedMove = "open" | GuidedAction | "resume" | "dismiss" | "validate" | "route" | "exclude" | "note";
/** What a start walks: the new feedback, or the partial ones (a need « plus tard », the others decided). */
export type GuidedScope = "new" | "partial";
/** What `POST /analysis/guided/start` walks (all optional: the new feedback); the chat's `open` button says the same. */
export type GuidedStart = { first?: number; scope?: GuidedScope; named?: number[]; again?: boolean };
/**
 * Why code refused the step (`guided.drive.Refusal`): nothing moved, the session is as the entry shows it. Rev 2 layer
 * 4a, about the feedback the PO named (`GuidedStep.feedback_ids`): `claimed` (another person analyses it), `not_found`,
 * `hors_analyse` (the PO took it out of the analysis); `statement`: « Modifier le besoin » refused (`detail`: the API's
 * reason, technical).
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
  | "hors_analyse"
  | "statement"
  /** The two-step analysis: a typed « non » on a step's card; a route for a need not on it; a note of no need's change. */
  | "stage_word"
  | "route"
  | "no_change";
/** The refusals about named feedback: their line names them. */
export type NamedRefusal = Extract<GuidedRefusal, "claimed" | "not_found" | "hors_analyse">;
const NAMED_REFUSALS: readonly GuidedRefusal[] = ["claimed", "not_found", "hors_analyse"];

/**
 * A button of a guided entry, sent with the PO's message (`Message.guided`, `guided.moves.GuidedButton`): code runs that
 * step, not the model. A card's answers name its `proposal_id`; « Reprendre », `open` and `dismiss` name none. `title`
 * with `edit` only; `statement` and / or `kind` with `edit_need` only (« Modifier le besoin », LN.4), and `need`, which
 * of a new request's needs. `open` answers René's question at a start: a `scope`, or `named` feedback read `again`
 * (« Oui » to « je le réanalyse ? »); `dismiss` is « Non » (nothing moves).
 */
export type GuidedButton = {
  action: GuidedAction | "resume" | "open" | "dismiss" | "validate" | "route" | "exclude" | "note";
  proposal_id?: number;
  /** The two-step analysis (ADR-127): the step's card it answers, by its feedback and step (no proposal). */
  feedback_id?: number;
  stage?: GuidedStage;
  route?: RouteChoice;
  /** `note`: the PO's change to a need (applied already, through `/changes`) and the need's number on the card. */
  change_id?: number;
  n?: number;
  title?: string;
  statement?: string;
  kind?: NeedKind;
  need?: number;
  scope?: GuidedScope;
  named?: number[];
  again?: boolean;
  /** Which guided loop it moves (rev 2 layer 4b): the analysis (absent), or the backlog's cleanup (`lib/cleanup.ts`). */
  flow?: "analysis" | "cleanup";
};

/** The answers a guided card gives (the proposal it answers is the entry's); « Ignorer »: the cleanup's card only. */
export type CardAnswer =
  | { action: "apply" | "later" | "excluded" | "reread" | "reject" }
  | { action: "edit"; title: string }
  | { action: "edit_need"; statement?: string; kind?: NeedKind; need?: number };

/** What a feedback taken held (`queue.Held`): needs, one of them a bug, praise, nothing, or orders aimed at René. */
export type GuidedHeld = "need" | "bug" | "compliment" | "question" | "flagged";

/** What the session found, counted by code: feedback taken, their open needs, those joining a request, new requests. */
export type GuidedFound = {
  feedback: number;
  needs: number;
  joins: number;
  creates: number;
  flagged?: number[];
  /** Of the needs found, those kept for later and those classed « sans suite » (rev 2 layer 4a). */
  later?: number;
  excluded?: number;
};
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
  /** The need's kind: a bug placed is said as one (rev 2 layer 4a; absent from older entries). */
  kind?: NeedKind | null;
  /** The needs the answer set aside: « Passer » says how many it keeps for later. */
  aside?: number;
  /** Another person decided the card first: nothing was applied. */
  by_other?: boolean;
};
/** Why « Réanalyser » wrote nothing: the new reading was invalid, twice. */
export type RereadFailure = "read_invalid";
/** The step as René tells it (`guided.lines.story`): code's counts, the chat's words. */
export type GuidedStory = {
  answered: GuidedAnswered | null;
  /** A feedback the PO named while a card waited: analysed right after it. */
  queued: number | null;
  /** « Réanalyser »: the feedback René reads again (« Je relis FB-n… »), and why it failed if it did (rev 2 layer 4a). */
  rereading?: number | null;
  reread_failed?: { feedback_id: number; reason: RereadFailure } | null;
  /** « Réanalyser »: the card it was pressed on; the new proposal is drawn in that card's place (René logic 2). */
  reread_card?: number | null;
  /** « Modifier le besoin » went through: René takes the PO's words into account (René logic 2); absent before. */
  need_edited?: boolean;
  took: GuidedTook[];
  /** The feedback this step passed over, another person's session holding them (rev 2 layer 4a). */
  claimed?: GuidedClaimed[];
  /** The card on screen is a further proposal of a feedback already told about. */
  another: boolean;
  found: GuidedFound | null;
  /** The two-step analysis (ADR-127): what the PO's answer to a step's card did, or a need's change told back. */
  stage?: StageTold | null;
};

/** What a step's answer did (`guided.lines.stage_of`): code's facts, the chat's words. */
export type StageTold = {
  told: "needs_validated" | "routed_one" | "routes_validated" | "kept_later" | "excluded" | "noted" | "settled_meanwhile";
  feedback_id: number | null;
  aside?: number;
  needs?: number;
  route?: {
    n: number;
    to: RouteTo;
    request: number | null;
    kind: NeedKind | null;
    title: string | null;
    by_rene: boolean;
    resolution?: Documented | null;
  } | null;
  routed?: Routed[];
  operation?: string;
  n?: number | null;
  before?: string;
  after?: string;
  choice?: "later" | "excluded" | null;
  undo?: boolean;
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
  /** The analysis's step (absent, or `analysis`); the cleanup's carries `cleanup` (`CleanupStep`, rev 2 layer 4b). */
  flow?: "analysis";
  move: GuidedMove;
  refused: GuidedRefusal | null;
  /** `title`: the title's problem (`empty`, `too_long`, `unchanged`, `not_editable`); `busy`: the API's reason. */
  detail: string | null;
  /** The named feedback a refusal is about, or those a named start took, in order (rev 2 layer 4a). */
  feedback_ids?: number[];
  /** A named start: the feedback left out, analysed already (« FB-x est déjà analysé : je m'occupe donc de FB-y. »). */
  analysed?: number[];
  /** A start on a scope: the one the PO chose, or the only kind waiting. */
  scope?: GuidedScope | null;
  /** Absent from entries written before René told his steps. */
  story?: GuidedStory;
  /** What René asked and waits for (rev 2 layer 4a). */
  asked?: GuidedAsked | null;
  /** The feedback left in the queue, the one on screen included (code's count); null once done (rev 2 layer 4a). */
  remaining?: number | null;
  view: Omit<GuidedView, "seen"> | null;
};

/** What an answer's `guided` carries: a step of the analysis, or of the backlog's cleanup (rev 2 layer 4b). */
export type GuidedEntry = GuidedStep | CleanupStep;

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
    (shown.stage ?? null) === (live.stage ?? null) &&
    (shown.progress?.taken ?? null) === (live.progress?.taken ?? null)
  );
}

/**
 * « Réanalyser » (René logic 2, the owner's pick): René updates the card on screen in place and answers under it, no
 * second card. The step that read the feedback again names the card it was pressed on: that card's place shows the new
 * proposal, and the step itself says only what René did. Null for any other step, or one refused.
 */
export function rereadCard(step: GuidedStep): number | null {
  if (step.move !== "reread" || step.refused !== null) return null;
  return step.story?.reread_card ?? null;
}

/**
 * The step whose card an entry's card place shows: its own, or the newest « Réanalyser » step that replaced it, down
 * the chain (`replaced`: each reread step by the card it was pressed on). A reread that failed keeps the same card.
 */
export function replacedCard(step: GuidedStep, replaced: ReadonlyMap<number, GuidedStep>): GuidedStep {
  let shown = step;
  for (let hops = 0; hops < replaced.size; hops += 1) {
    const card = shown.view?.proposal_id ?? null;
    const next = card === null ? undefined : replaced.get(card);
    if (next === undefined || next === shown) break;
    shown = next;
    if ((next.view?.proposal_id ?? null) === card) break; // failed: the same card waits again
  }
  return shown;
}

/** A current entry waiting on a card: the card's answers, « Passer » and « Arrêter »; paused or crashed: « Reprendre ». */
export function stepButtons(step: GuidedStep, live: GuidedView | undefined): StepButtons {
  if (!live || !isCurrent(step, live)) return { decide: false, aside: [] };
  // René's question about the card (a typed « non »): its two answers stand for the card's, under the card above.
  if (step.asked?.kind === "ask_aside") return { decide: false, aside: [] };
  if (live.status === "waiting" && live.proposal_id !== null) return { decide: true, aside: ["skip", "stop"] };
  // A step's card (ADR-127) holds its own answers; between two feedback, « Retour suivant » and « Arrêter là » do.
  if (live.status === "waiting" && live.stage) return { decide: false, aside: [] };
  if (live.status === "paused" && live.pause?.reason === "between") return { decide: false, aside: [] };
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
    /** « Modifier le besoin » taken into account (René logic 2). */
    needEdited: string;
    placed: (need: string, request: string) => string;
    /** A bug placed: where the PO finds it (Priorisation › Bugs). */
    bug: (need: string, request: string) => string;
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
    /** Another person decided the card first. */
    byOther: string;
  };
  /** What a start says before its first feedback: named feedback left out or taken in order, the scope it took. */
  started: {
    analysed: (done: string, n: number, taken: string) => string;
    order: (keys: string) => string;
    scope: Record<GuidedScope, (n: number) => string>;
  };
  /** « Non » to René's question: nothing moves. */
  dismissed: string;
  /** A refusal's subject when code named no feedback. */
  thisFeedback: string;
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
  rereadFailed: (key: string, reason: RereadFailure | null) => string;
  ask: {
    scope: (n: number, p: number, keys: string) => string;
    reanalyse: (keys: string, n: number) => string;
    reanalyseNeed: (need: string, key: string) => string;
    aside: string;
  };
  tally: Record<GuidedOutcome, (n: number) => string>;
  tallyLabel: string;
  /** The cards passed over without the PO's decision (`passedItems`). */
  passedLabel: string;
  /** The step bar's controls, what each does (their tooltips). */
  hints: { skip: string; stop: string; resume: string };
  /** A card's own lines: the card that replaced it, and a decision the API refused (422), said calmly. */
  card: {
    replacedBy: (what: string) => string;
    refusedChoice: string;
    refusedNeed: string;
  };
  /** Keys joined as a sentence says them: « FB-1 et FB-2 », « FB-1, FB-2 et FB-3 ». */
  keys: (keys: string[]) => string;
  /** The two-step analysis (ADR-127, the analysis-flow boards 3 to 6). */
  stage: StageWords;
};

/** The words of the two-step analysis's cards and lines (board 5's table). */
export type StageWords = {
  /** The card's title while it waits, and the step under it (« FB-931 · Aurevial Solutions · étape 1 sur 2 : les besoins »). */
  waiting: string;
  /** Under the key and the account: « étape 1 sur 2 : les besoins ». */
  stepOf: Record<GuidedStage, string>;
  /** The card's status chip: waiting, step 1 settled, the feedback's end. */
  chip: { waiting: string; validated: string; ended: string };
  /** Step 1 settled: the card folds to its head (« Besoins de FB-931 validés », « 1 reformulé par vous »). */
  validated: { title: (key: string) => string; sub: (mine: number) => string };
  /** The end: « Analyse de FB-931 terminée », « 3 besoins · 2 rangés · 1 plus tard ». */
  ended: { title: (key: string) => string; sub: (needs: number, counts: ReturnType<typeof routedCounts>) => string };
  /** The ended card's lines, one per need (« rejoint REQ-306 »). */
  endRow: { joins: string; opens: string; later: string; excluded: string; moved: string; answered: Record<Documented, string> };
  /** The panel's header while a step's card waits on its feedback, and its hint. */
  panelTitle: (stage: GuidedStage) => string;
  panelHint: Record<GuidedStage, string>;
  validateNeeds: string;
  validateRoutes: (n: number) => string;
  later: string;
  more: string;
  reread: string;
  exclude: string;
  /** The « Autres choix » items' lines, and the step-2 « Plus tard »'s. */
  hints: { reread: string; exclude: string; later: string; laterRoutes: string };
  next: (key: string | null) => string;
  stopHere: string;
  /** « Arrêter là » went through: René's line. */
  stopped: string;
  /** A route as the card says it. */
  joins: (request: string) => string;
  leaves: (from: string, to: string) => string;
  newRequest: (kind: string) => string;
  laterRoute: string;
  excludedRoute: string;
  /** A need the documentation answers (« déjà possible », « déjà livré »): no request, « Valider » writes nothing. */
  answeredRoute: Record<Documented, string>;
  why: string;
  whyAside: Record<AsideWhy, string>;
  yours: string;
  backToRene: string;
  destination: string;
  another: string;
  anotherHint: string;
  /** No request of the need's kind matches the words typed. */
  noMatch: string;
  /** René's route on top: « peut rejoindre » and the request. */
  canJoin: string;
  /** A need of the routes card placed or set aside since René proposed (`movedSince`): what the card says instead. */
  movedNow: { request: string; excluded: string };
  /** Code's route for a need already in a request (the panel): « reste dans » and the request. */
  stays: string;
  /** Code's route for a need the documentation answers: « Déjà possible », « Déjà livré », then what it means. */
  answered: Record<Documented, string>;
  answeredHint: string;
  /**
   * The panel's routes card, whether or not a session runs (owner, 2026-12-14): the quiet action that opens it under
   * a need, its close, and why a need cannot leave its request (`last_need`).
   */
  routes: { open: string; openHint: string; close: string; alone: (request: string) => string };
  kindLabel: string;
  /** The new request's title: René's draft, or the PO's own. */
  titleBy: (rene: boolean) => string;
  themeNone: string;
  newOne: string;
  nowhere: string;
  theme: string;
  noTheme: string;
  titleLabel: string;
  evidence: (n: number) => string;
  /** Board 6: a need kept « plus tard », settled from its panel (or with René). */
  aside: {
    /** « Gardé pour plus tard par René le 13 déc. : aucune demande proche. » `by` null: no entry says who. */
    reason: (by: "po" | "rene" | null, day: string, why: AsideWhy | null) => string;
    settle: string;
    whereTo: string;
    file: string;
    withRene: string;
  };
  /** The need's one-click answers (card and panel). */
  menu: { label: (n: number) => string; judge: string; remove: string; removeHint: string; add: string; addHint: string };
  /** What the PO's message shows for a step's answer, or a need's change. */
  said: {
    validate: string;
    validateRoutes: (n: number) => string;
    later: string;
    reread: string;
    exclude: string;
    route: (n: number, where: string) => string;
    removed: (n: number) => string;
    judged: (n: number, verdict: string) => string;
    added: string;
  };
  /** What a step's answer did (`StageTold`), as René says it. */
  told: {
    needsValidated: (needs: number) => string;
    routedOne: (n: number, where: string, byRene: boolean) => string;
    newTitle: (n: number, title: string) => string;
    ended: (parts: string[]) => string;
    /** « Valider » wrote nothing (every need the documentation answers): « Rien à ranger : … ». */
    nothingFiled: (parts: string[]) => string;
    endPart: {
      joins: (n: number, request: string) => string;
      opens: (n: number, request: string) => string;
      waits: (n: number) => string;
      excluded: (n: number) => string;
      moved: (n: number) => string;
      /** « le besoin 2 reste sans demande : déjà possible ». */
      answered: (n: number, words: string) => string;
    };
    /** Step 2 had nothing to route: every need was placed or set aside on a page while step 1 waited. */
    settledMeanwhile: (key: string) => string;
    keptLater: (key: string, aside: number) => string;
    excluded: (key: string) => string;
    noted: {
      edit_need: (n: number) => string;
      kind: (n: number, kind: string) => string;
      delete_need: (n: number) => string;
      add_need: (n: number, words: string) => string;
      judge_need: (n: number, verdict: string) => string;
      split_need: (n: number) => string;
      later: (n: number, key: string) => string;
      excluded: (n: number) => string;
      undo: (n: number) => string;
      other: string;
    };
    needsAsk: string;
  };
};

const fb = (id: number) => formatKey("feedback", id);
const ASK_LISTED = 5; // the keys a scope question lists, new then partial, then « … » (`lines.ASK_LISTED`)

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
    const keys = ids.length > 0 ? w.keys(ids.map(fb)) : w.thisFeedback;
    const line = w.refusedAbout[refused as NamedRefusal](keys, Math.max(ids.length, 1));
    return line.charAt(0).toUpperCase() + line.slice(1); // « Ce retour… » when code named none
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
  const story = step.story;
  // « Réanalyser »: the feedback read again, said instead of the decision.
  if (story?.rereading != null) return w.answered.reread(fb(story.rereading));
  // « Modifier le besoin »: the card closed uncounted; René says he takes the PO's words into account.
  if (story?.need_edited) return w.answered.needEdited;
  const a = story?.answered;
  if (!a) return null;
  if (a.by_other) return w.answered.byOther;
  const applied = a.outcome === "applied" || a.outcome === "edited";
  if (applied && a.operation === "place" && a.need && a.request) {
    return a.kind === "bug" ? w.answered.bug(a.need, a.request) : w.answered.placed(a.need, a.request);
  }
  if (applied && a.operation === "create" && a.title) return w.answered.created(a.title, a.outcome === "edited");
  switch (a.outcome) {
    case "reread": {
      // An entry written before `rereading`: the feedback read again, or the one on screen.
      const again = story?.took.find((took) => took.again)?.feedback_id ?? step.view?.feedback_id ?? null;
      return again === null ? null : w.answered.reread(fb(again));
    }
    case "skipped":
      return w.answered.skipped(a.aside ? a.aside : null);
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
  if (!story || step.refused !== null || step.move === "dismiss") return [];
  const lines: StoryLine[] = [...startedLines(step, w)];
  const answered = answeredLine(step, w);
  if (answered) lines.push(answered);
  const current = step.view?.feedback_id ?? null;
  if (story.queued !== null && current !== null) lines.push(w.queued(fb(current), fb(story.queued)));
  // Passed over because another person's session held them: this step's (an older entry: the session's, at its start).
  const claimed = story.claimed ?? (step.move === "open" ? (step.view?.claimed ?? []) : []);
  for (const c of claimed) lines.push(w.claimed(fb(c.feedback_id)));
  story.took.forEach((took, i) => {
    lines.push(tookLine(took, i > 0 || (story.answered !== null && !took.again), w));
  });
  if (story.another) lines.push(w.another);
  if (story.stage) lines.push(...stageLines(story.stage, w));
  const found = story.found;
  if (found && found.feedback > 0) {
    lines.push(w.total(found));
    // Code's counts of the needs found (an older entry: the session's tally).
    const tally = step.view?.tally ?? {};
    const later = found.later ?? tally.later ?? 0;
    const excluded = found.excluded ?? tally.excluded ?? 0;
    if (found.needs > 0 && later + excluded > 0) lines.push(w.aside(later, excluded));
  }
  const flagged = found?.flagged ?? [];
  if (flagged.length > 0) lines.push(w.flaggedEnd(flagged.map(fb).join(", "), flagged.length));
  return lines;
}

/**
 * What a start says before its first feedback (§3.10 A): the named feedback left out as analysed already and those it
 * takes, or several named taken in order; then the scope it took, with the queue's count. Nothing when René asked.
 */
export function startedLines(step: GuidedStep, w: GuidedWords): string[] {
  if (step.move !== "open" || step.refused !== null || step.asked) return [];
  const lines: string[] = [];
  const named = step.feedback_ids ?? [];
  const analysed = step.analysed ?? [];
  if (analysed.length > 0 && named.length > 0) {
    lines.push(w.started.analysed(w.keys(analysed.map(fb)), analysed.length, w.keys(named.map(fb))));
  } else if (named.length > 1) {
    lines.push(w.started.order(w.keys(named.map(fb))));
  }
  const total = step.view?.progress?.total ?? 0;
  if (step.scope && total > 0) lines.push(w.started.scope[step.scope](total));
  return lines;
}

/** What the PO's answer did, for an entry written before René told his steps (no story). */
export function movedLine(step: GuidedStep, w: GuidedWords): string | null {
  if (step.move === "dismiss" && step.refused === null) return w.dismissed;
  // « Arrêter là » between two feedback (ADR-127): the session stays where it is.
  if (step.move === "stop" && step.refused === null && step.view?.pause?.reason === "between") return w.stage.stopped;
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
  const failed = step.story?.reread_failed ?? null;
  if (failed) lines.push(w.rereadFailed(fb(failed.feedback_id), failed.reason));
  else if (view.reread_failed && key) lines.push(w.rereadFailed(key, null));
  // Between two feedback (ADR-127), the end line said it: « Retour suivant » and « Arrêter là » are the step's answers.
  if (view.status === "paused" && view.pause && view.pause.reason !== "between") {
    lines.push(w.paused[view.pause.reason]);
    if (view.pause.reason === "po" && step.remaining != null) lines.push(w.remaining(step.remaining));
  }
  // Step 1's card just opened (not a need's change told back on it): what the PO does with it.
  if (view.status === "waiting" && view.stage === "needs" && step.move !== "note" && step.refused === null) {
    lines.push(w.stage.told.needsAsk);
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

/** An ask's answer: its label, what the PO's message shows, and the typed button code reads. */
export type AskChoice = { id: string; label: string; said: string; button: GuidedButton };

/** René's question (§3.10 A, C, H), with code's counts and lists. */
export function askLine(asked: GuidedAsked, w: GuidedWords): string {
  switch (asked.kind) {
    case "ask_scope": {
      const all = [...asked.new, ...asked.partial];
      const listed = all.slice(0, ASK_LISTED).map(fb).join(", ");
      const more = all.length > ASK_LISTED ? "…" : "";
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

/**
 * The answers René's question offers, two each, as typed buttons (`guided.moves.GuidedButton`): the scope to start on
 * (`open` with `scope`); « Oui » reads the named feedback again (`open`, `named`, `again`), « Non » closes the question
 * (`dismiss`); « Plus tard » / « Sans suite » decide the card the question is about.
 */
export function askChoices(asked: GuidedAsked, w: GuidedWords): AskChoice[] {
  switch (asked.kind) {
    case "ask_scope":
      return [
        { id: "new", label: w.choices.scopeNew(asked.new.length), said: w.said.scopeNew, button: { action: "open", scope: "new" } },
        {
          id: "partial",
          label: w.choices.scopePartial(asked.partial.length),
          said: w.said.scopePartial,
          button: { action: "open", scope: "partial" },
        },
      ];
    case "ask_reanalyse":
      return [
        { id: "yes", label: w.said.yes, said: w.said.yes, button: { action: "open", named: asked.feedback_ids, again: true } },
        { id: "no", label: w.said.no, said: w.said.no, button: { action: "dismiss" } },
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
 * Whether René's question still waits: the thread's latest entry (any later message answered it, or moved on), showing
 * where the session stands (an ask with no session here: always), and a question about a card while that card is still
 * the one on screen.
 */
export function askOpen(step: GuidedStep, live: GuidedView | undefined, latest = true): boolean {
  const asked = step.asked;
  if (!asked || step.refused !== null || !latest) return false;
  if (step.view !== null && !isCurrent(step, live)) return false;
  if (asked.kind === "ask_aside") return live?.status === "waiting" && live.proposal_id === asked.proposal_id;
  return true;
}

// ── The two-step analysis in the chat (ADR-127, board 5) ───────────────────────────────────────────────

/** The verdicts' words, as the panel shows them (`t.feedback.resolutions`), for a need's change told back. */
export type VerdictWords = Readonly<Record<string, string>>;

/**
 * A route as the card and the lines say it: « rejoindre REQ-306 », « une nouvelle demande (bug) », « plus tard »,
 * « déjà possible ».
 */
export function routeWhere(
  route: Pick<Route, "to" | "request" | "kind"> & { resolution?: Documented | null },
  w: GuidedWords,
): string {
  switch (route.to) {
    case "request":
      return w.stage.joins(route.request === null ? "" : formatKey("request", route.request));
    case "new":
      return w.stage.newRequest(w.kinds[route.kind ?? "feature"]);
    case "later":
      return w.stage.laterRoute;
    case "excluded":
      return w.stage.excludedRoute;
    case "answered":
      return w.stage.answeredRoute[route.resolution ?? "exists"];
  }
}

/** The end line's parts, the routed needs first in their order, then those set aside (code's facts, board 5). */
export function endParts(routed: readonly Routed[], w: GuidedWords): string[] {
  const order = [...routed].sort((a, b) => Number(isAside(a)) - Number(isAside(b)) || a.n - b.n);
  const p = w.stage.told.endPart;
  return order.map((r) => {
    const request = r.request === null ? "" : formatKey("request", r.request);
    if (!r.done) return p.moved(r.n);
    if (r.to === "request") return p.joins(r.n, request);
    if (r.to === "new") return p.opens(r.n, request);
    if (r.to === "answered") return p.answered(r.n, w.stage.answeredRoute[r.resolution ?? "exists"]);
    return r.to === "later" ? p.waits(r.n) : p.excluded(r.n);
  });
}

const isAside = (r: Routed) => r.to === "later" || r.to === "excluded" || r.to === "answered";

/** Whether « Valider » wrote anything: a need placed or set aside (a need the documentation answers writes nothing). */
const wroteAny = (routed: readonly Routed[]) => routed.some((r) => r.done && r.to !== "answered");

/** What a step's answer did, in René's words (`StageTold`); `verdicts`: the verdicts' names for a judged need. */
export function stageLines(told: StageTold, w: GuidedWords, verdicts: VerdictWords = {}): string[] {
  const s = w.stage.told;
  const key = told.feedback_id === null ? w.thisFeedback : fb(told.feedback_id);
  switch (told.told) {
    case "needs_validated":
      return [s.needsValidated(told.needs ?? 0)];
    case "routed_one": {
      const route = told.route;
      if (!route) return [];
      if (!route.by_rene && route.to === "new") return [s.newTitle(route.n, route.title ?? "")];
      return [s.routedOne(route.n, routeWhere(route, w), route.by_rene)];
    }
    case "routes_validated": {
      const routed = told.routed ?? [];
      if (routed.length === 0) return [];
      const parts = endParts(routed, w);
      return [wroteAny(routed) ? s.ended(parts) : s.nothingFiled(parts)];
    }
    case "settled_meanwhile":
      return [s.settledMeanwhile(key)];
    case "kept_later":
      return [s.keptLater(key, told.aside ?? 0)];
    case "excluded":
      return [s.excluded(key)];
    case "noted":
      return [notedLine(told, key, w, verdicts)];
  }
}

function notedLine(told: StageTold, key: string, w: GuidedWords, verdicts: VerdictWords): string {
  const s = w.stage.told.noted;
  const n = told.n ?? 0;
  if (told.undo) return s.undo(n);
  switch (told.operation) {
    case "edit_need":
      return told.after === "feature" || told.after === "bug" ? s.kind(n, told.after) : s.edit_need(n);
    case "delete_need":
      return s.delete_need(n);
    case "add_need":
      return s.add_need(n, told.after ?? "");
    case "judge_need":
      return s.judge_need(n, verdicts[told.after ?? ""] ?? told.after ?? "");
    case "split_need":
      return s.split_need(n);
    case "release":
      return told.choice === "excluded" ? s.excluded(n) : s.later(n, key);
    default:
      return s.other;
  }
}

/**
 * The step's card an entry shows (board 5): the needs card (step 1) or the routes card (step 2) while it waits on its
 * feedback; once its step went on, the folded line: step 1 validated, or the feedback's end. Null: no step's card.
 */
export type StageCard =
  | { kind: "needs"; feedbackId: number }
  | { kind: "routes"; feedbackId: number; routes: NeedRoute[]; drafted: Drafted[] };

export function stageCard(step: GuidedStep): StageCard | null {
  const view = step.view;
  if (!view || view.feedback_id === null || step.refused !== null) return null;
  if (view.status !== "waiting" && view.status !== "paused") return null;
  if (view.stage === "needs") return { kind: "needs", feedbackId: view.feedback_id };
  if (view.stage === "routes") return { kind: "routes", feedbackId: view.feedback_id, routes: view.routes ?? [], drafted: view.drafted ?? [] };
  return null;
}

/** The feedback's end the step told (« Valider les n » went through), for the folded card's title. */
export function endedOf(step: GuidedStep): { feedbackId: number; routed: Routed[] } | null {
  const told = step.story?.stage;
  if (!told || told.told !== "routes_validated" || told.feedback_id === null || !told.routed) return null;
  return { feedbackId: told.feedback_id, routed: told.routed };
}

/** Between two feedback (ADR-127): the step offers « Retour suivant · FB-n » and « Arrêter là », while current. */
export function betweenOf(step: GuidedStep, live: GuidedView | undefined): { next: number | null } | null {
  if (!live || !isCurrent(step, live) || live.status !== "paused" || live.pause?.reason !== "between") return null;
  return { next: live.next_feedback ?? null };
}
