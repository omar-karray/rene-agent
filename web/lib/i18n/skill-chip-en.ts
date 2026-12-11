/**
 * The skill chip's words in English: the twin of `skill-chip-fr.ts` (rev 2 layer 5, plan L6.1). Imports as there.
 */

import { BRAND } from "../brand.ts";
import type { SkillChipWords } from "../skill-chip.ts";

export const SKILL_CHIP_EN: SkillChipWords = {
  choose: "Skill",
  chooseLabel: `Choose a skill for ${BRAND.name}`,
  chipLabel: (title, pinned) => `Skill: ${title}${pinned ? " (pinned)" : ""}. Change, pin or leave`,
  menuTitle: `${BRAND.name}'s skill`,
  noneHint: `Without a skill, ${BRAND.name} answers with the base actions.`,
  activeHint: `${BRAND.name} follows the skill's method, with its tools on top of the base actions, until you leave it.`,
  loading: "Loading the skills…",
  listFailed: "The skill list does not answer.",
  empty: "No skill on this tool set.",
  pin: "Pin",
  unpin: "Unpin",
  pinHint: `Pinned, ${BRAND.name} stays in this skill: he never switches by himself.`,
  pinnedMark: "pinned",
  leave: "Leave",
  leaveLabel: (title) => `Leave the skill « ${title} »`,
  busy: "An answer is running: you can change the skill once it is done.",
  pending: "Changing…",
  errors: {
    busy: "The skill did not change: an answer was running. Try again once it is done.",
    gone: "The skill did not change: it is no longer offered.",
    failed: "The skill did not change. Try again in a moment.",
  },
};
