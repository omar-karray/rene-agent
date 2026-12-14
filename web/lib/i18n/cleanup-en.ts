/**
 * The guided cleanup in the assistant's chat, in English: the twin of `cleanup-fr.ts` (LT 5c, rev 2 layer 4b). Imports as
 * there.
 */

import {
  CLEANUP_KINDS,
  CLEANUP_OUTCOMES,
  KEYS,
  type CleanupCandidate,
  type CleanupKind,
  type CleanupOutcome,
  type CleanupWords,
} from "../cleanup.ts"; // with its extension: `node --test` loads it

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const { req, theme, need } = KEYS;

const FOUND: Record<CleanupKind, [string, string]> = {
  duplicate: ["duplicate", "duplicates"],
  thin_request: ["request with a single need", "requests with a single need"],
  thin_theme: ["nearly empty theme", "nearly empty themes"],
  homeless_need: ["need with no request", "needs with no request"],
  waiting_need: ["need waiting for a long time", "needs waiting for a long time"],
};
const TALLY: Record<CleanupOutcome, [string, string]> = {
  applied: ["applied", "applied"],
  edited: ["applied with your title", "applied with your title"],
  rejected: ["ignored", "ignored"],
  skipped: ["skipped", "skipped"],
  later: ["kept for later", "kept for later"],
  excluded: ["closed with no follow-up", "closed with no follow-up"],
  stale: ["stale", "stale"],
  done: ["already done by you", "already done by you"],
};

function why(c: CleanupCandidate): string {
  switch (c.kind) {
    case "duplicate": {
      const close = c.similarity === null ? "" : ` (${Math.round(c.similarity * 100)} % alike)`;
      return `${req(c.subject)} and ${req(c.into)} say the same thing${close}: I suggest merging ${req(c.subject)} into ${req(c.into)}.`;
    }
    case "thin_request":
      return `${req(c.subject)} holds a single need: I suggest taking it out of the requests. Its need: « No follow-up » or « Later »?`;
    case "thin_theme":
      return c.into === null
        ? `${theme(c.subject)} no longer holds any request: I suggest deleting it.`
        : `${theme(c.subject)} holds a single request: I suggest merging it into ${theme(c.into)}, the closest theme.`;
    case "homeless_need":
      return `The need ${need(c.subject)} is in no request, and none looks like it: I suggest making it a new request.`;
    case "waiting_need": {
      const aside = c.aside === "excluded" ? "closed with no follow-up" : "kept for later";
      return `The need ${need(c.subject)} has been ${aside} for ${plural(c.waited_days ?? 0, "day", "days")}: I suggest making it a new request, or you leave it aside.`;
    }
  }
}

function decided(c: CleanupCandidate | null, outcome: CleanupOutcome): string {
  switch (outcome) {
    case "rejected":
      return "Understood, I leave everything as it is: nothing changed. I won't suggest it again.";
    case "skipped":
      return "Point skipped: it comes back at the next cleanup.";
    case "stale":
      return "This card was stale (the backlog changed meanwhile): nothing was applied.";
    case "done":
      return "Already done by you: nothing more to apply.";
  }
  if (c === null) return "Done.";
  const fate = outcome === "later" ? "kept for later" : outcome === "excluded" ? "closed with no follow-up" : null;
  switch (c.kind) {
    case "duplicate":
      return `Done: ${req(c.subject)} joined ${req(c.into)}.`;
    case "thin_request":
      return `Done: ${req(c.subject)} is taken out, its need ${fate ?? "kept for later"}.`;
    case "thin_theme":
      return c.into === null ? `Done: ${theme(c.subject)} is deleted.` : `Done: ${theme(c.subject)} joined ${theme(c.into)}.`;
  }
  if (fate !== null) return `Noted: the need ${need(c.subject)} is ${fate}.`;
  return `Done: the need ${need(c.subject)} has its new request${outcome === "edited" ? ", with your title" : ""}.`;
}

function entry(found: Partial<Record<CleanupKind, number>>): string {
  const n = CLEANUP_KINDS.reduce((sum, k) => sum + (found[k] ?? 0), 0);
  const detail = CLEANUP_KINDS.filter((k) => (found[k] ?? 0) > 0)
    .map((k) => plural(found[k] ?? 0, ...FOUND[k]))
    .join(", ");
  return `I'm tidying the backlog: ${plural(n, "point to review", "points to review")} (${detail}). I'll show them to you one by one: you decide each.`;
}

function done(tally: Partial<Record<CleanupOutcome, number>>, moot: number): string {
  const said = CLEANUP_OUTCOMES.filter((o) => (tally[o] ?? 0) > 0)
    .map((o) => plural(tally[o] ?? 0, ...TALLY[o]))
    .join(", ");
  let line = "The cleanup is done." + (said ? ` Your decisions: ${said}.` : "");
  if (moot === 1) line += " 1 point no longer applied: I skipped it.";
  else if (moot > 1) line += ` ${moot} points no longer applied: I skipped them.`;
  return line;
}

export const CLEANUP_EN: CleanupWords = {
  said: {
    apply: "Apply",
    edit: (title: string) => `Edit: « ${title} »`,
    reject: "Ignore",
    skip: "Skip",
    stop: "Stop",
    resume: "Resume",
    later: "Later",
    excluded: "No follow-up",
  },
  why,
  decided,
  entry,
  nothing: "I see nothing to tidy: the backlog is in order.",
  current: "The cleanup is under way: here is the point where you were.",
  resumed: (at: number, of: number) => `I'm resuming the cleanup: point ${at} of ${of}.`,
  card: (at: number, of: number, line: string) => `Point ${at} of ${of} · ${line}`,
  stopped: (left: number) => `I'll stop here: ${plural(left, "point is", "points are")} left. « Resume » goes back where you were.`,
  done,
  hints: {
    skip: "Skip this point: it comes back at the next cleanup.",
    stop: "Stop the cleanup: « Resume » comes back where you were.",
    resume: "Resume the cleanup at the point where you left it.",
  },
  crashed: "The cleanup stopped on an error on my side: nothing is lost. « Resume » starts again from the same point.",
  refused: {
    not_on_screen: "This card is no longer the one on screen: the cleanup moved on since. Here is the current point.",
    nothing_waiting: "No cleanup point is waiting for a decision.",
    not_paused: "The cleanup is not stopped: nothing to resume.",
    busy: "A step of the cleanup is already running, or another analysis is changing the backlog. Try again in a moment.",
    title: "This title could not be kept: nothing was applied.",
    choice: "« Later » and « No follow-up » decide a need's fate: this card is decided with Apply or Ignore.",
    choose: (request: string) => `For ${request}, choose its need's fate: « No follow-up » or « Later »?`,
    unavailable: "The guided cleanup is not available here.",
  },
};
