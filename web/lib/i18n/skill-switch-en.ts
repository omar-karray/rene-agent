/**
 * René's switch line in English: the twin of `skill-switch-fr.ts`. The skills' short names are the web's, by skill
 * name (the API sends them in French); a skill not listed here says the API's name.
 */

import type { SwitchWords } from "../skill-switch.ts";

export const SKILL_SWITCH_EN: SwitchWords = {
  switch: (mode) => `Switching to ${mode} mode.`,
  stay: (mode) => `I'm staying in ${mode} (pinned).`,
  leave: (mode) => `Leaving ${mode} mode.`,
  leaveUnknown: "Leaving the skill.",
  modes: { analyser: "Analysis", organiser: "Organising", point: "Daily briefing", story: "Story" },
  entries: { story: (mode, subject) => `Switching to ${mode} mode, for ${subject}.` },
  ends: {
    story_pushed: (mode, ref) => `The story is sent${ref ? ` (${ref})` : ""}: leaving ${mode} mode.`,
    story_rejected: (mode) => `The story is rejected: leaving ${mode} mode.`,
    story_deleted: (mode) => `The story is deleted: leaving ${mode} mode.`,
    bug_pushed: (mode, ref) => `The bug sheet is sent${ref ? ` (${ref})` : ""}: leaving ${mode} mode.`,
    bug_rejected: (mode) => `The bug sheet is rejected: leaving ${mode} mode.`,
    bug_deleted: (mode) => `The bug sheet is deleted: leaving ${mode} mode.`,
  },
};
