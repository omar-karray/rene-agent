/**
 * The workbench's sessions (ADR-120, the owner's round 1 of 2026-12-11): pure helpers of the Sessions card, the
 * « Edit sessions » sheet and the « New session » dialog, so `node --test` runs lib/bench-sessions.test.ts without
 * React.
 *
 * A session is one model asked a set. Its run controls belong to it: « Launch all » (its first questions only, several
 * passes, the questions that write on the opt-in) and « Relaunch » of its ticked questions (as a launch asks or with the
 * turns they follow, here or in a new session), with one set of options per session. Its figures in the sheet are the
 * API's (`GET /console/bench/sessions`: code's tally on each question's latest answer, the PO's grades), only added up
 * here. The name a new session will get is previewed as the API makes it (`api/app/bench/naming.py`); the API stays the
 * one that names it.
 */
import type { SessionRow } from "../components/bench/api";
import type { SelectionSlot } from "./bench-selection";

/** Passes of one launch, a session each: the API's bound (`api/app/bench/routes/asking.py`). */
export const MAX_REPEAT = 10;
/** A session's name, at most (`api/app/bench/naming.py`). */
export const NAME_CHARS = 60;
const SLUG_CHARS = 50;
const FALLBACK = "model";

/** How a session's runs ask: « Launch all »'s limit and passes; a relaunch's replay and where it goes; for both, the
 * opt-in to the questions that write. */
export type RunOptions = { limit: number | null; repeat: number; writes: boolean; replay: boolean; newSession: boolean };
export const DEFAULT_RUN: RunOptions = { limit: null, repeat: 1, writes: false, replay: false, newSession: false };

/** Anything off the default: the options button says so. */
export const optionsChanged = (o: RunOptions): boolean => o.limit !== null || o.repeat > 1 || o.writes || o.replay || o.newSession;

/** Lowercase, every run of other characters one `-`, no `-` or `.` at either end (naming.py's `_normal`). */
function normal(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9.]+/g, "-")
    .replace(/^[-.]+|[-.]+$/g, "");
}

/** The model's part of a name: `google/gemma-4-26b-a4b` → `gemma-4-26b-a4b`. */
export function slugOf(model: string): string {
  const last = model.split("/").pop() ?? "";
  return normal(last).slice(0, SLUG_CHARS).replace(/[-.]+$/, "") || FALLBACK;
}

/** The name the session will get: the PO's, in the bench's form; else the model's slug and four hex digits the API
 * draws (shown as `····`). `tooLong`: the API will refuse it. */
export type NamePreview = { name: string; generated: boolean; tooLong: boolean };

export function namePreview(model: string | null, typed: string): NamePreview {
  const own = normal(typed);
  if (own) return { name: own, generated: false, tooLong: own.length > NAME_CHARS };
  return { name: `${slugOf(model ?? "")}-····`, generated: true, tooLong: false };
}

/** A session's figures, as the sheet reads them: answered of the set, not answered (never got their chance, ADR-096),
 * code's verdicts, the PO's grades. */
export type SessionFigures = {
  questions: number;
  answered: number;
  notAnswered: number;
  passed: number;
  partial: number;
  failed: number;
  graded: number;
  mean: number | null;
};

export function sessionFigures(row: SessionRow): SessionFigures {
  const missed = Object.values(row.totals.not_answered ?? {}).reduce((n, k) => n + (k ?? 0), 0);
  return {
    questions: row.questions,
    answered: row.grades.answered,
    notAnswered: missed,
    passed: row.totals.passed ?? 0,
    partial: row.totals.partial ?? 0,
    failed: row.totals.failed ?? 0,
    graded: row.grades.graded,
    mean: row.grades.mean,
  };
}

/*
 * One session, one chat (owner, 2026-12-11): the same session is never shown in both chats. Every way in (a chat's
 * dropdown, « Open in A/B », « New session »'s « Opens in ») offers the other chat's session disabled, and a state that
 * holds it in both (an old one) keeps it in A and clears B.
 */

export const otherChat = (slot: SelectionSlot): SelectionSlot => (slot === "a" ? "b" : "a");

/** The chats' sessions with the rule applied: the same session in A and B stays in A only. */
export function oneChatEach<T extends number | null | undefined>(ids: Record<SelectionSlot, T>): Record<SelectionSlot, T | null> {
  return ids.a !== null && ids.a !== undefined && ids.a === ids.b ? { a: ids.a, b: null } : ids;
}

/** Whether `session` may open in `slot`: not when the other chat shows it. */
export function canOpenIn(slot: SelectionSlot, session: number, ids: Record<SelectionSlot, number | null>): boolean {
  return ids[otherChat(slot)] !== session;
}
