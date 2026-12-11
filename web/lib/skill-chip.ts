/**
 * The skill chip under René's composer (rev 2 layer 5, plan L6.1), as pure rules: what it says in each state, which
 * of its menu's choices are open, and the calm line after a refused change. The chip sits beside the model chip: the
 * thread's skill (`ThreadFocus.skill`), one click to choose another (`GET /assistant/skills`), a pin to keep it, « Quitter »
 * to leave it. Code's words, neutral ink: the skill is a method René follows, not something the model wrote.
 *
 * No React, no DOM: `node --test` reads it as it is (lib/skill-chip.test.ts walks every state in French and English).
 */

/** A skill as the chip lists it: `SkillView` from lib/assistant.ts, narrowed to what the chip reads. */
export type ChipSkill = { name: string; title: string; description: string; command: string };

/** The three faces of the chip: no skill (it offers one, quietly), a skill, a pinned skill. */
export type SkillChipState = "none" | "active" | "pinned";

/** What the API answered to a change, by kind: 409 a turn runs, 404 the skill or thread is gone, anything else. */
export type SkillErrorKind = "busy" | "gone" | "failed";

/** The change the PO asked for and is waiting on. */
export type SkillPending = "start" | "leave" | "pin" | null;

/** The skills' list as the menu reads it: loading, refused, or the skills. */
export type SkillList = "loading" | "failed" | readonly ChipSkill[];

export type SkillChipWords = {
  /** The chip with no skill: a quiet offer. */
  choose: string;
  chooseLabel: string;
  /** The chip with a skill: its accessible name (what it is, then what a click does). */
  chipLabel: (title: string, pinned: boolean) => string;
  menuTitle: string;
  /** The menu's last line, without and with a skill. */
  noneHint: string;
  activeHint: string;
  loading: string;
  listFailed: string;
  empty: string;
  pin: string;
  unpin: string;
  pinHint: string;
  pinnedMark: string;
  leave: string;
  leaveLabel: (title: string) => string;
  /** Why the choices wait: a turn runs, or a change is on its way. */
  busy: string;
  pending: string;
  errors: Record<SkillErrorKind, string>;
};

export type SkillChipInput = {
  skill: ChipSkill | null;
  pinned: boolean;
  running: boolean;
  pending: SkillPending;
  skills: SkillList;
  error: SkillErrorKind | null;
};

export type SkillOption = ChipSkill & { current: boolean };

export type SkillChipView = {
  state: SkillChipState;
  /** The chip's words: « Compétence » with none, else the skill's title. */
  label: string;
  ariaLabel: string;
  pinned: boolean;
  /** Why the menu's choices are closed now, or null: they are open. The chip itself always opens to read. */
  locked: string | null;
  /** The menu's list: every skill, the current one marked; or the line that stands in for it. */
  options: readonly SkillOption[];
  listLine: string | null;
  canPin: boolean;
  canLeave: boolean;
  hint: string;
  /** The calm line after a refused change, or null. */
  errorLine: string | null;
};

export function chipState(skill: ChipSkill | null, pinned: boolean): SkillChipState {
  if (skill === null) return "none";
  return pinned ? "pinned" : "active";
}

/** A refused change, by kind: 409 while a turn runs, 404 a skill or thread the API no longer has, else failed. */
export function skillErrorKind(status: number | null): SkillErrorKind {
  if (status === 409) return "busy";
  if (status === 404) return "gone";
  return "failed";
}

/** Everything the chip and its menu show, from the thread's skill and what is happening now. */
export function skillChip(input: SkillChipInput, w: SkillChipWords): SkillChipView {
  const { skill, running, pending, skills, error } = input;
  const pinned = skill !== null && input.pinned;
  const state = chipState(skill, pinned);
  const locked = running ? w.busy : pending !== null ? w.pending : null;
  const list = typeof skills === "string" ? [] : skills;
  const listLine = skills === "loading" ? w.loading : skills === "failed" ? w.listFailed : list.length === 0 ? w.empty : null;
  return {
    state,
    label: skill === null ? w.choose : skill.title,
    ariaLabel: skill === null ? w.chooseLabel : w.chipLabel(skill.title, pinned),
    pinned,
    locked,
    options: list.map((s) => ({ ...s, current: s.name === skill?.name })),
    listLine,
    canPin: skill !== null && locked === null,
    canLeave: skill !== null && locked === null,
    hint: skill === null ? w.noneHint : w.activeHint,
    errorLine: error === null ? null : w.errors[error],
  };
}

/** The change a choice in the menu asks for: none when the PO picks the skill already running. */
export function choiceOf(current: ChipSkill | null, picked: string): { start: string } | null {
  return current?.name === picked ? null : { start: picked };
}
