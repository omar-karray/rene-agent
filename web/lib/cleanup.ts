/**
 * The guided cleanup of the backlog in René's chat (LT 5c, rev 2 layer 4b; `api/app/assistant/cleanup/`): « fais le
 * ménage dans le backlog » inside « Organiser les demandes », one card at a time, run by code with no model call.
 *
 * Types of a cleanup step (`answer.guided` with `flow: "cleanup"`, `cleanup.lines.payload`), the pure rules the chat
 * follows (which answers an entry offers), and every line René says of a step, worded through `CleanupWords`
 * (`lib/i18n/cleanup-fr.ts`, `cleanup-en.ts`): the French ones are the API transcript's own words
 * (`api/app/assistant/cleanup/lines.py`), so the thread and the chat say the same thing. Code gives the keys and the
 * counts. `node --test` runs this file as is: its imports name their files whole, or are types.
 */
import type { ChangeOperation } from "./changes";
import { formatKey } from "./keys.ts"; // with its extension: `node --test` loads it

/** What code found to tidy, in its fixed order (`cleanup.candidates.Kind`). */
export const CLEANUP_KINDS = ["duplicate", "thin_request", "thin_theme", "homeless_need", "waiting_need"] as const;
export type CleanupKind = (typeof CLEANUP_KINDS)[number];

/** One thing to tidy (`cleanup.candidates.Candidate`): its subject, where a merge goes, and the line's figures. */
export type CleanupCandidate = {
  kind: CleanupKind;
  subject: number;
  into: number | null;
  similarity: number | null;
  requests: number | null;
  aside: "later" | "excluded" | null;
  waited_days: number | null;
};

/** What became of a card (`cleanup.graph.Outcome`), in the tally's fixed order. */
export const CLEANUP_OUTCOMES = ["applied", "edited", "rejected", "skipped", "later", "excluded", "stale", "done"] as const;
export type CleanupOutcome = (typeof CLEANUP_OUTCOMES)[number];

export type CleanupStatus = "idle" | "waiting" | "paused" | "running" | "crashed" | "done";

/** The session after the step (`cleanup.session.CleanupView`). */
export type CleanupView = {
  status: CleanupStatus;
  progress: { total: number; taken: number; left: number } | null;
  candidate: CleanupCandidate | null;
  proposal_id: number | null;
  found: Partial<Record<CleanupKind, number>>;
  tally: Partial<Record<CleanupOutcome, number>>;
  moot: number;
  last: { proposal_id: number; outcome: CleanupOutcome; candidate: CleanupCandidate | null } | null;
};

/** The lines a step tells, in order (`cleanup.lines.Told`). */
export type CleanupLine = "decided" | "entry" | "nothing" | "current" | "resumed" | "card" | "stopped" | "done" | "crashed";
export type CleanupTold = {
  line: CleanupLine;
  candidate: CleanupCandidate | null;
  outcome: CleanupOutcome | null;
  at: number | null;
  of: number | null;
  found: Partial<Record<CleanupKind, number>>;
  tally: Partial<Record<CleanupOutcome, number>>;
  moot: number;
  left: number | null;
};

/** Why code refused the step (`cleanup.drive.Refusal`): nothing moved. */
export type CleanupRefusal =
  | "not_on_screen"
  | "nothing_waiting"
  | "not_paused"
  | "busy"
  | "title"
  | "choice"
  | "choose"
  | "unavailable";

/** The PO's answers to a cleanup card (`cleanup.graph.Action`), and « Reprendre ». */
export type CleanupAction = "apply" | "edit" | "reject" | "skip" | "later" | "excluded" | "stop";
export type CleanupMove = "open" | CleanupAction | "resume";

/** A cleanup step, as the answer carries it (`answer.guided`, told apart by its `flow`). */
export type CleanupStep = {
  flow: "cleanup";
  move: CleanupMove;
  refused: CleanupRefusal | null;
  detail: string | null;
  told: CleanupTold[];
  view: CleanupView | null;
};

/** Whether a guided entry is a cleanup step (an analysis step carries no `flow`, or `analysis`). */
export function isCleanup(step: { flow?: string }): step is CleanupStep {
  return step.flow === "cleanup";
}

/** A need's key: needs have no panel of their own, so no chip (`api/app/domain/keys.py`: BES). */
export const needKey = (id: number) => `BES-${id}`;
const req = (id: number | null) => (id === null ? "?" : formatKey("request", id));
const theme = (id: number | null) => (id === null ? "?" : formatKey("theme", id));

/** The keys a line names: requests, themes and needs, as code gave them. */
export type CleanupKeys = { req: (id: number | null) => string; theme: (id: number | null) => string; need: (id: number) => string };
export const KEYS: CleanupKeys = { req, theme, need: needKey };

/** Every line of a cleanup step, per language. Each takes code's keys and counts; the words are fixed. */
export type CleanupWords = {
  /** What the PO's message shows when they press a button (code reads the button). */
  said: {
    apply: string;
    edit: (title: string) => string;
    reject: string;
    skip: string;
    stop: string;
    resume: string;
    later: string;
    excluded: string;
  };
  /** Why code proposes the card on screen. */
  why: (c: CleanupCandidate) => string;
  /** What the PO's answer did. */
  decided: (c: CleanupCandidate | null, outcome: CleanupOutcome) => string;
  entry: (found: Partial<Record<CleanupKind, number>>) => string;
  nothing: string;
  current: string;
  resumed: (at: number, of: number) => string;
  card: (at: number, of: number, why: string) => string;
  stopped: (left: number) => string;
  done: (tally: Partial<Record<CleanupOutcome, number>>, moot: number) => string;
  crashed: string;
  refused: Record<Exclude<CleanupRefusal, "choose">, string> & { choose: (request: string) => string };
  /** The step bar's controls, what each does (their tooltips). */
  hints: { skip: string; stop: string; resume: string };
};

/** A told line in the PO's language. */
export function toldLine(t: CleanupTold, w: CleanupWords): string {
  switch (t.line) {
    case "decided":
      return w.decided(t.candidate, t.outcome ?? "applied");
    case "entry":
      return w.entry(t.found);
    case "nothing":
      return w.nothing;
    case "current":
      return w.current;
    case "resumed":
      return w.resumed(t.at ?? 0, t.of ?? 0);
    case "card":
      return t.candidate ? w.card(t.at ?? 0, t.of ?? 0, w.why(t.candidate)) : "";
    case "stopped":
      return w.stopped(t.left ?? 0);
    case "done":
      return w.done(t.tally, t.moot);
    case "crashed":
      return w.crashed;
  }
}

/** Why code refused the step; null when it moved. « Choose » names the request whose need's fate is asked. */
export function refusalLine(step: CleanupStep, w: CleanupWords): string | null {
  if (step.refused === null) return null;
  if (step.refused === "choose") return w.refused.choose(req(step.view?.candidate?.subject ?? null));
  return w.refused[step.refused];
}

/** Every line of the step, in order: a refusal first, then what it told. */
export function stepLines(step: CleanupStep, w: CleanupWords): string[] {
  const refused = refusalLine(step, w);
  const said = step.told.filter((t) => !(t.line === "decided" && cardSaysIt(t)));
  return [...(refused ? [refused] : []), ...said.map((t) => toldLine(t, w)).filter(Boolean)];
}

/** The candidates whose card proposes a new request (`cardOperation` « create »): set aside, it closes unapplied. */
const NEW_REQUEST: readonly CleanupKind[] = ["homeless_need", "waiting_need"];

/**
 * Whether the card the PO just answered already says what the « decided » line would (layer 4b join, no double line):
 * the card stays in the thread, above, and its footer tells an applied change in the same « C'est fait » words
 * (`organise-lines.ts`), a stale or done one too. A need set aside from a new request's card is the line's to say (the
 * card closed unapplied), and so are « Ignorer » (the line adds that the card will not come back) and « Passer ».
 */
export function cardSaysIt(t: CleanupTold): boolean {
  switch (t.outcome) {
    case "applied":
    case "edited":
    case "stale":
    case "done":
      return true;
    case "later":
    case "excluded":
      return t.candidate !== null && !NEW_REQUEST.includes(t.candidate.kind); // « Pas une demande » applied
    default:
      return false;
  }
}

/** The change a candidate's card proposes (`api/app/cleanup/cards.py` `card_of`). */
export function cardOperation(c: CleanupCandidate): ChangeOperation {
  switch (c.kind) {
    case "duplicate":
      return "merge";
    case "thin_request":
      return "delete";
    case "thin_theme":
      return c.into === null ? "delete_theme" : "merge_theme";
    case "homeless_need":
    case "waiting_need":
      return "create";
  }
}

/** The answers a cleanup card offers, by its operation: a need's fate where there is one to choose (LT 5b). */
export function cleanupCardButtons(operation: ChangeOperation): ("apply" | "edit" | "later" | "excluded" | "reject")[] {
  if (operation === "delete") return ["excluded", "later", "reject"];
  if (operation === "create") return ["apply", "edit", "later", "excluded", "reject"];
  return ["apply", "reject"];
}

/**
 * What an entry offers, beside its card: only the thread's latest entry, still waiting or stopped, answers (an older
 * one is the thread's memory). Waiting: the card's answers, « Passer » and « Arrêter »; paused or crashed: « Reprendre ».
 */
export function cleanupButtons(step: CleanupStep, latest: boolean): { decide: boolean; aside: ("skip" | "stop" | "resume")[] } {
  const view = step.view;
  if (!latest || view === null) return { decide: false, aside: [] };
  if (view.status === "waiting" && view.proposal_id !== null) return { decide: true, aside: ["skip", "stop"] };
  if (view.status === "paused" || view.status === "crashed") return { decide: false, aside: ["resume"] };
  return { decide: false, aside: [] };
}

/**
 * The card the entry shows: the one waiting on screen, or the one its lines present (« Point 2 sur 5 · », « voici le
 * point où vous en étiez ») when the cleanup stopped over it. A stop alone does not show it again: the step before
 * holds it. None once the cleanup ended.
 */
export function cardShown(step: CleanupStep): number | null {
  const view = step.view;
  if (view === null || view.proposal_id === null) return null;
  if (view.status === "waiting") return view.proposal_id;
  const presents = step.told.some((told) => told.line === "card" || told.line === "current");
  return view.status === "paused" && presents ? view.proposal_id : null;
}
