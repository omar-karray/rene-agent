/**
 * The thread's skill as it changes (rev 2 layer 5, plan L6), on the web's side of the API's `skills/switch.py`:
 *
 * - the routes the chip calls: `POST …/skill {name, target?}` starts one, `DELETE …/skill` leaves it; each answers the
 *   focus (`FocusView`);
 * - a change made in a turn: the `skill` event of the stream, and the `skill` entry the thread keeps
 *   (`{name, by: po|rene, reason: start|auto|end|leave, left, ended_on?}`, `name` the skill active after it);
 * - the window header's title, which follows the active skill when the conversation is named by a command.
 *
 * **No line, no pin** (ADR-127 (1) and (2), René logic 2): a change is never said in the thread (« Je passe en mode
 * Analyse. » is gone); the composer's chip shows the skill and follows the stream at once (`focusAfterSkill`). A thread
 * written before keeps entries with `pinned` and `line`: they read, and say nothing.
 *
 * No React, no fetch: `node --test` reads it as it is (lib/skill-switch.test.ts).
 */

/** Who changed the skill: the PO, or René's code. */
export type SkillBy = "po" | "rene";
/** Why: the PO started it, René's code loaded it on a clear action, its end event, the PO left it. */
export type SkillReason = "start" | "auto" | "end" | "leave";

/** One change of the thread's skill, as the stream sends it and the thread keeps it. */
export type SkillChange = {
  /** The skill active after the change; null: none. */
  name: string | null;
  by: SkillBy;
  reason: SkillReason;
  /** The skill the change left (an end, René's switch from another); null otherwise or from an older thread. */
  left: string | null;
  /** The end event, on an end (`story_pushed`, `bug_deleted`…). */
  ended_on?: string;
};

/** The thread's entry for a change (`GET /assistant/threads/{id}`); `at` is null for one the stream just sent. */
export type SkillEntry = { kind: "skill"; turn: number; at: string | null } & SkillChange;

/** A skill as these rules read it: `SkillView` (lib/assistant.ts), narrowed. */
export type SwitchSkill = { name: string; title: string; command: string };

const BY: readonly string[] = ["po", "rene"];
// `pin` from a thread written before the pin went (René logic 2): read, so the entry is kept, and says nothing.
const REASONS: readonly string[] = ["start", "auto", "end", "leave", "pin"];

/** A change read from the API, or null when it is not one (a field missing or of another kind). */
export function skillChangeOf(raw: unknown): SkillChange | null {
  if (typeof raw !== "object" || raw === null) return null;
  const { name, by, reason, left, ended_on } = raw as Record<string, unknown>;
  if (name !== null && typeof name !== "string") return null;
  if (typeof by !== "string" || !BY.includes(by)) return null;
  if (typeof reason !== "string" || !REASONS.includes(reason)) return null;
  return {
    name,
    by: by as SkillBy,
    reason: (reason === "pin" ? "start" : reason) as SkillReason,
    left: typeof left === "string" ? left : null,
    ...(typeof ended_on === "string" ? { ended_on } : {}),
  };
}

/** A thread's `skill` entry, read; null when malformed (the thread drops it, as it drops a malformed « after » line). */
export function skillEntryOf(raw: unknown): SkillEntry | null {
  const change = skillChangeOf(raw);
  if (change === null) return null;
  const { turn, at } = raw as Record<string, unknown>;
  if (typeof turn !== "number" || (at !== null && at !== undefined && typeof at !== "string")) return null;
  return { kind: "skill", turn, at: at ?? null, ...change };
}

// ── The routes ─────────────────────────────────────────────────────────────────────────────────────────

/** A call to the skill API: `assistantApi` sends it (`request`, `jsonBody`). */
export type SkillRoute =
  | { path: string; method: "POST"; body: { name: string; target?: string } }
  | { path: string; method: "DELETE" };

const skillPath = (threadId: string) => `/assistant/threads/${encodeURIComponent(threadId)}/skill`;

export const skillRoutes = {
  /** 200 the focus; 404 unknown skill or thread, 409 while a turn runs, 422 a bad target. */
  start: (threadId: string, name: string, options: { target?: string } = {}): SkillRoute => ({
    path: skillPath(threadId),
    method: "POST",
    body: { name, ...(options.target ? { target: options.target } : {}) },
  }),
  /** « Quitter »: 200 the focus; 409 while a turn runs. */
  leave: (threadId: string): SkillRoute => ({ path: skillPath(threadId), method: "DELETE" }),
};

// ── The chip, mid-turn ─────────────────────────────────────────────────────────────────────────────────

type FocusLike<S> = { skill: S | null };

/**
 * The focus after a change the stream sent, so the chip follows it at once (the focus read at the turn's end confirms
 * it). Null when the skill is not one the list knows: the caller reads the focus again.
 */
export function focusAfterSkill<S extends { name: string }, F extends FocusLike<S>>(
  focus: F,
  change: Pick<SkillChange, "name">,
  skills: readonly S[],
): F | null {
  if (change.name === null) return { ...focus, skill: null };
  const skill = skills.find((s) => s.name === change.name);
  return skill === undefined ? null : { ...focus, skill };
}

// ── The header ─────────────────────────────────────────────────────────────────────────────────────────

const COMMAND = /^\/([a-z_]+)(?=\s|$)\s*/;

/**
 * The window header's title: the conversation's, but one named by a skill's command (« /analyser », « /organiser
 * REQ-212 ») follows the active skill, so it never shows the command of a skill René has left: « /story REQ-212 » after
 * a switch, « REQ-212 » with no skill (null: « René » alone). Any other title is the PO's words, kept.
 */
export function headerTitle(title: string | null, skills: readonly SwitchSkill[], active: SwitchSkill | null): string | null {
  if (title === null) return null;
  const match = COMMAND.exec(title);
  if (match === null || !skills.some((s) => s.command === `/${match[1]}`)) return title;
  const rest = title.slice(match[0].length).trim();
  if (active === null) return rest || null;
  return rest ? `${active.command} ${rest}` : active.command;
}
