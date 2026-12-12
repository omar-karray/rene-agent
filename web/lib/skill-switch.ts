/**
 * The thread's skill as it changes (rev 2 layer 5, plan L6), on the web's side of the API's `skills/switch.py`:
 *
 * - the routes the chip calls: `POST …/skill {name, target?, pinned?}` starts one, `PATCH …/skill {pinned}` pins or
 *   unpins it, `DELETE …/skill` leaves it (its pin with it); each answers the focus (`FocusView`, `pinned` included);
 * - a change made in a turn: the `skill` event of the stream, and the `skill` entry the thread keeps
 *   (`{name, pinned, by: po|rene, reason: start|auto|end|leave|pin, line}`, `name` the skill active after it);
 * - René's switch line, written by the web in the PO's locale from the change's data, never the model's words (the
 *   API's `line` is the French one, the transcript's): « Je passe en mode Analyse. », « Je reste en Organisation
 *   (épinglée). », « Je quitte le mode Analyse. ». The PO's own changes say nothing: they made them;
 * - the window header's title, which follows the active skill when the conversation is named by a command.
 *
 * No React, no fetch: `node --test` reads it as it is (lib/skill-switch.test.ts).
 */

/** Who changed the skill: the PO, or René's code. */
export type SkillBy = "po" | "rene";
/** Why: the PO started it, René's code loaded it (or stayed, pinned), its end event, the PO left it, pinned it. */
export type SkillReason = "start" | "auto" | "end" | "leave" | "pin";

/** One change of the thread's skill, as the stream sends it and the thread keeps it. */
export type SkillChange = {
  /** The skill active after the change; null: none. */
  name: string | null;
  pinned: boolean;
  by: SkillBy;
  reason: SkillReason;
  /** René's line in French (the transcript's); null for the PO's own change. The web writes its own. */
  line: string | null;
  /**
   * A skill's own line (rev 2 layer 4b, map §1.5), present only when it has one: the key it loads for (« Je passe en
   * mode Story, pour REQ-12. »), the end event and the key that end names (« La story est envoyée (CAD-4) … »).
   */
  subject?: string;
  ended_on?: string;
  ref?: string | null;
};

/** The thread's entry for a change (`GET /assistant/threads/{id}`); `at` is null for one the stream just sent. */
export type SkillEntry = { kind: "skill"; turn: number; at: string | null } & SkillChange;

/** A skill as these rules read it: `SkillView` (lib/assistant.ts), narrowed. `mode`: absent from an older API. */
export type SwitchSkill = { name: string; title: string; command: string; mode?: string };

const BY: readonly string[] = ["po", "rene"];
const REASONS: readonly string[] = ["start", "auto", "end", "leave", "pin"];

/** A change read from the API, or null when it is not one (a field missing or of another kind). */
export function skillChangeOf(raw: unknown): SkillChange | null {
  if (typeof raw !== "object" || raw === null) return null;
  const { name, pinned, by, reason, line, subject, ended_on, ref } = raw as Record<string, unknown>;
  if (name !== null && typeof name !== "string") return null;
  if (typeof pinned !== "boolean" || typeof by !== "string" || !BY.includes(by)) return null;
  if (typeof reason !== "string" || !REASONS.includes(reason)) return null;
  if (line !== null && typeof line !== "string") return null;
  return {
    name,
    pinned,
    by: by as SkillBy,
    reason: reason as SkillReason,
    line,
    ...(typeof subject === "string" ? { subject } : {}),
    ...(typeof ended_on === "string" ? { ended_on } : {}),
    ...(typeof ref === "string" ? { ref } : {}),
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
  | { path: string; method: "POST"; body: { name: string; target?: string; pinned?: boolean } }
  | { path: string; method: "PATCH"; body: { pinned: boolean } }
  | { path: string; method: "DELETE" };

const skillPath = (threadId: string) => `/assistant/threads/${encodeURIComponent(threadId)}/skill`;

export const skillRoutes = {
  /** 200 the focus; 404 unknown skill or thread, 409 while a turn runs, 422 a bad target. Unpinned unless `pinned`. */
  start: (threadId: string, name: string, options: { target?: string; pinned?: boolean } = {}): SkillRoute => ({
    path: skillPath(threadId),
    method: "POST",
    body: {
      name,
      ...(options.target ? { target: options.target } : {}),
      ...(options.pinned ? { pinned: true } : {}),
    },
  }),
  /** 200 the focus; 404 unknown thread or no skill (« no skill to pin in this conversation »), 409 while a turn runs. */
  pin: (threadId: string, pinned: boolean): SkillRoute => ({ path: skillPath(threadId), method: "PATCH", body: { pinned } }),
  /** « Quitter », its pin with it: 200 the focus; 409 while a turn runs. */
  leave: (threadId: string): SkillRoute => ({ path: skillPath(threadId), method: "DELETE" }),
};

// ── The chip, mid-turn ─────────────────────────────────────────────────────────────────────────────────

type FocusLike<S> = { skill: S | null; pinned?: boolean };

/**
 * The focus after a change the stream sent, so the chip follows it at once (the focus read at the turn's end confirms
 * it). Null when the skill is not one the list knows: the caller reads the focus again.
 */
export function focusAfterSkill<S extends { name: string }, F extends FocusLike<S>>(
  focus: F,
  change: Pick<SkillChange, "name" | "pinned">,
  skills: readonly S[],
): F | null {
  if (change.name === null) return { ...focus, skill: null, pinned: false };
  const skill = skills.find((s) => s.name === change.name);
  return skill === undefined ? null : { ...focus, skill, pinned: change.pinned };
}

// ── René's switch line ─────────────────────────────────────────────────────────────────────────────────

export type SwitchWords = {
  switch: (mode: string) => string;
  stay: (mode: string) => string;
  leave: (mode: string) => string;
  /** When the skill left is not known: a thread whose skill was started with the chip, read again. */
  leaveUnknown: string;
  /** The skills' short names in this locale, by skill name; missing: the API's `mode` (French), else the title. */
  modes: Record<string, string>;
  /** A skill's own entry line on its subject (a key), by skill name; missing: `switch` (rev 2 layer 4b). */
  entries: Record<string, (mode: string, subject: string) => string>;
  /** A skill's own end line, by end event (`ended_on`), naming its key when it has one; missing: `leave`. */
  ends: Record<string, (mode: string, ref: string | null) => string>;
};

/** The French end line the API writes (`END_LINE`), to know which skill a change left when the thread does not say. */
const API_END_LINE = (mode: string) => `Je quitte le mode ${mode}.`;

function modeOf(skill: SwitchSkill, w: SwitchWords): string {
  return w.modes[skill.name] ?? skill.mode ?? skill.title;
}

/**
 * The line René says for a change, in the PO's locale; null for the PO's own (they made it). `before`: the skill active
 * before it, which an end needs (the change names the skill after it: none).
 */
export function switchLine(change: SkillChange, before: string | null, skills: readonly SwitchSkill[], w: SwitchWords): string | null {
  if (change.by !== "rene") return null;
  const named = (name: string | null) => (name === null ? undefined : skills.find((s) => s.name === name));
  if (change.reason === "end") {
    const left = named(before) ?? skills.find((s) => change.line === API_END_LINE(s.mode ?? s.title));
    const own = change.ended_on !== undefined ? w.ends[change.ended_on] : undefined;
    if (left && own) return own(modeOf(left, w), change.ref ?? null);
    return left ? w.leave(modeOf(left, w)) : w.leaveUnknown;
  }
  if (change.reason !== "auto") return null;
  const skill = named(change.name);
  if (skill === undefined) return change.line; // a skill this list does not know: the API's own line
  if (change.pinned) return w.stay(modeOf(skill, w));
  const own = change.subject !== undefined ? w.entries[skill.name] : undefined;
  return own ? own(modeOf(skill, w), change.subject ?? "") : w.switch(modeOf(skill, w));
}

/** Every skill entry's line in a thread, walked in order so an end knows the skill it left. */
export function switchLines<E extends { kind: string }>(
  entries: readonly E[],
  skills: readonly SwitchSkill[],
  w: SwitchWords,
): ReadonlyMap<E, string> {
  const lines = new Map<E, string>();
  let current: string | null = null;
  for (const entry of entries) {
    if (entry.kind !== "skill") continue;
    const change = entry as unknown as SkillEntry;
    const line = switchLine(change, current, skills, w);
    if (line !== null) lines.set(entry, line);
    current = change.name;
  }
  return lines;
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
