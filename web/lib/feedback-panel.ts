/**
 * The feedback panel's pure rules (B « Preuves liées », design-2/feedback-panel/spec.md): the message's paragraphs and
 * subject line, its fold at 9 lines, René's state on the panel's line (the Flux marks, flux spec § 0.2), the live
 * reading's decisions, and the reveal of a landed reading at the chat's pace (lib/typing.ts). No clock, no DOM: the
 * callers pass the time and the measures. `node --test` runs this file as is: its imports name their files whole, or
 * are types.
 */
import type { FeedbackStatus } from "./flux";
import type { GuidedView } from "./guided";
import type { NeedView } from "./product";
import { allot, fieldKey, type Field } from "./typing.ts"; // with its extension: `node --test` loads it

// ── The message ─────────────────────────────────────────────────────────────────────────────────────

/** A paragraph of the customer's text, with where it starts in the text (the quotes' marks are placed by offset). */
export type Paragraph = { start: number; text: string };

/** The text's paragraphs, split on blank lines; a paragraph keeps its own line breaks. */
export function paragraphsOf(text: string): Paragraph[] {
  const found: Paragraph[] = [];
  const blank = /\n[ \t\r]*\n\s*/g; // Windows line ends too (« \r\n\r\n »: e-mails)
  let from = 0;
  const push = (to: number) => {
    const raw = text.slice(from, to);
    const lead = raw.length - raw.trimStart().length;
    const body = raw.trim();
    if (body) found.push({ start: from + lead, text: body });
  };
  for (const match of text.matchAll(blank)) {
    push(match.index);
    from = match.index + match[0].length;
  }
  push(text.length);
  return found;
}

/** A subject line is one line at most this long. */
const SUBJECT_MAX = 120;
const CLOSES = /[.!?…:;,]$/;

/**
 * The message's subject, when its first paragraph is one: a single short line with no closing punctuation, and more
 * text after it (« Ajouter les dépendances dans le Gantt »). A greeting (« Bonjour l'équipe, ») or a sentence is body.
 */
export function withSubject(paragraphs: readonly Paragraph[]): { subject: Paragraph | null; body: Paragraph[] } {
  const [first, ...rest] = paragraphs;
  const isSubject =
    first !== undefined &&
    rest.length > 0 &&
    !first.text.includes("\n") &&
    first.text.length <= SUBJECT_MAX &&
    !CLOSES.test(first.text);
  return isSubject ? { subject: first, body: rest } : { subject: null, body: [...paragraphs] };
}

/** The message folds past this many lines (M1). */
export const FOLD_LINES = 9;

/**
 * Whether a message of this rendered height folds, and how many lines the fold hides (« 12 lignes de plus »): lines
 * counted from the height at the text's line height; a paragraph's margin is no line.
 */
export function foldOf(height: number, lineHeight: number, lines = FOLD_LINES): { folds: boolean; more: number } {
  if (!(height > 0 && lineHeight > 0)) return { folds: false, more: 0 };
  const total = Math.floor(height / lineHeight + 0.25);
  return total > lines ? { folds: true, more: total - lines } : { folds: false, more: 0 };
}

// ── René's state (flux spec § 0.2) ──────────────────────────────────────────────────────────────────

/** René's analysis state of a feedback, R0 to R5: one mark, the same on the Flux row and on the panel's line. */
export type ReneState = "unread" | "to_decide" | "partial" | "analysed" | "out" | "claimed";

/** Resolutions the documentation answers: such a need asks for no decision (`domain.needs.is_open`). */
const ANSWERED = new Set(["exists", "shipped"]);

export type StateFacts = {
  analysed: boolean;
  needs: readonly Pick<NeedView, "request_id" | "resolution" | "flagged" | "aside">[];
  /** The analysis status the page knows (Flux's row, `analysis/guided/states.py`); absent elsewhere. */
  status?: FeedbackStatus | null;
  /** Another person's session holds it (ADR-116). */
  claimedBy?: string | null;
};

/**
 * The first state that applies, in the Flux order: out, claimed, not read, to decide, partial, analysed. The page's
 * status says « partial » and « out »; without it (the panel opened off Flux), the reading says whether a need still
 * waits on the PO: not placed, not answered by the documentation, not flagged, not set aside; a need kept « plus tard »
 * (its `aside`, ADR-127) makes it « partial » once no other waits.
 */
export function feedbackState(f: StateFacts): ReneState {
  if (f.status === "excluded") return "out";
  if (f.claimedBy) return "claimed";
  if (!f.analysed) return "unread";
  if (f.status === "new") return "to_decide";
  if (f.status === "partial") return "partial";
  if (f.status === "analysed") return "analysed";
  const open = f.needs.filter((n) => n.request_id === null && !ANSWERED.has(n.resolution ?? "") && !n.flagged);
  if (open.some((n) => !n.aside)) return "to_decide";
  return open.some((n) => n.aside?.choice === "later") ? "partial" : "analysed";
}

// ── The live reading (spec § 4) ─────────────────────────────────────────────────────────────────────

/**
 * `live`: René reads it now (frame 1); `landing`: he finished, the panel waits for the refetched detail (and, after a
 * guided step, the guided view that says whether he could read it); `failed`: he could not (the Failed frame).
 */
export type LivePhase = "idle" | "live" | "landing" | "failed";

export type LiveState = {
  phase: LivePhase;
  /** What showed him reading: a guided step in the chat, or an analysis run. */
  source: "guided" | "run" | null;
  /** The fetch times of the detail and of the guided view the last time he was seen reading: a refetch after them
   * brings what he did. */
  since: { data: number; guided: number };
  /** The detail's fetch time that brought a reading in live: the reveal's key; null when none landed. */
  landed: number | null;
};

export const IDLE_LIVE: LiveState = { phase: "idle", source: null, since: { data: 0, guided: 0 }, landed: null };

/** A landing waits this long for its refetches, then gives up (`giveUp`: the API did not answer). */
export const LANDING_MAX_MS = 15_000;

export type LiveInput = {
  /** A guided step reads this feedback now (`GUIDED_READING_KEY`). */
  guided: boolean;
  /** An analysis run runs and this feedback is still unread. */
  run: boolean;
  analysed: boolean;
  /** When the detail was last fetched. */
  dataAt: number;
  /** When the guided view was last fetched (0: never). */
  guidedAt: number;
  /** The guided view says René could not read it (`guidedFailed`). */
  guidedFailed: boolean;
};

/** The live state after what the panel sees now. */
export function nextLive(s: LiveState, i: LiveInput): LiveState {
  if (i.guided || i.run) {
    const since = { data: i.dataAt, guided: i.guidedAt };
    const source = i.guided ? "guided" : "run";
    const same = s.phase === "live" && s.source === source && s.since.data === since.data && s.since.guided === since.guided;
    return same ? s : { phase: "live", source, since, landed: s.landed };
  }
  if (s.phase === "live" || s.phase === "landing") return land(s, i);
  return s;
}

/** Done reading: the reveal once the refetches it waits for came back (a guided step's says if he failed). */
function land(s: LiveState, i: LiveInput): LiveState {
  const fresh = i.dataAt > s.since.data && (s.source !== "guided" || i.guidedAt > s.since.guided);
  if (!fresh) return s.phase === "landing" ? s : { ...s, phase: "landing" };
  if (s.source === "guided" && i.guidedFailed) return { ...s, phase: "failed" };
  return { ...s, phase: "idle", landed: i.analysed ? i.dataAt : null };
}

/** A landing that waited `LANDING_MAX_MS` for nothing: back to what the detail says, nothing revealed. */
export function giveUp(s: LiveState): LiveState {
  return s.phase === "landing" ? { ...s, phase: "idle", landed: null } : s;
}

/** The poll's pace when a run's trace is not live (a run of another process). */
export const LIVE_POLL_MS = 2_000;

/** How the panel follows a running analysis while its feedback is unread: the run's trace, else a poll. */
export function runFollow(r: { running: boolean; analysed: boolean; traceLost: boolean }): "none" | "trace" | "poll" {
  if (!r.running || r.analysed) return "none";
  return r.traceLost ? "poll" : "trace";
}

/**
 * Whether the guided view says René could not read this feedback: its latest pass noted `read_failed`, or « Réanalyser »
 * failed on it (`reread_failed`, the session's feedback).
 */
export function guidedFailed(
  view: Pick<GuidedView, "reread_failed" | "feedback_id" | "seen"> | undefined,
  id: number,
): boolean {
  if (!view) return false;
  if (view.reread_failed && view.feedback_id === id) return true;
  const last = view.seen.find((s) => s.feedback_id === id); // newest first
  return last?.notes.includes("read_failed") ?? false;
}

// ── The reveal (spec § 4, « Motion ») ───────────────────────────────────────────────────────────────

/** A need as the reveal writes it: René's statement, then the quote shown (none for a flagged feedback). */
export type RevealedNeed = { statement: string; quote: string | null };

/** The facts line: it fades in first, nothing typed. */
export const FACTS_FIELD = fieldKey(0);
/** A need's fields, `i` from 0 in reading order: statement, quote, where (tags and request), route. */
export const statementField = (i: number) => fieldKey(i + 1, 1);
export const quoteField = (i: number) => fieldKey(i + 1, 2);
export const whereField = (i: number) => fieldKey(i + 1, 3);
export const routeField = (i: number) => fieldKey(i + 1, 4);

/** The reading as one typed entry: its fields in reading order; what is not text has no length (it fades in). */
export function readingFields(needs: readonly RevealedNeed[]): Field[] {
  return [
    { key: FACTS_FIELD, len: 0 },
    ...needs.flatMap((n, i) => [
      { key: statementField(i), len: n.statement.length },
      { key: quoteField(i), len: n.quote?.length ?? 0 },
      { key: whereField(i), len: 0 },
      { key: routeField(i), len: 0 },
    ]),
  ];
}

export type Revealed = {
  /** Characters shown per field. */
  shown: ReadonlyMap<string, number>;
  /** The fields the writing has reached: each one before it is whole. */
  reached: ReadonlySet<string>;
  done: boolean;
};

/** The reading after `budget` characters (`Infinity`: whole, reduced motion). */
export function revealAt(fields: readonly Field[], budget: number): Revealed {
  const { shown, written } = allot(fields, budget === Infinity ? Number.MAX_SAFE_INTEGER : budget);
  const reached = new Set<string>();
  for (const f of [...fields].sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 : 0))) {
    reached.add(f.key);
    if ((shown.get(f.key) ?? 0) < f.len) break;
  }
  return { shown, reached, done: written };
}
