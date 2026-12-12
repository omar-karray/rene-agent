/**
 * René's switch line in French (rev 2 layer 5, plan L6.5): what he says when his code changes the thread's skill.
 * Written by the web from the change's data (`lib/skill-switch.ts`); the skills' short names come from the API
 * (`mode`, set in each SKILL.md), so French needs none here. The English twin is `skill-switch-en.ts`.
 */

import type { SwitchWords } from "../skill-switch.ts";

export const SKILL_SWITCH_FR: SwitchWords = {
  switch: (mode) => `Je passe en mode ${mode}.`,
  stay: (mode) => `Je reste en ${mode} (épinglée).`,
  leave: (mode) => `Je quitte le mode ${mode}.`,
  leaveUnknown: "Je quitte la compétence.",
  modes: {},
  entries: { story: (mode, subject) => `Je passe en mode ${mode}, pour ${subject}.` },
  ends: {
    story_pushed: (mode, ref) => `La story est envoyée${ref ? ` (${ref})` : ""} : je quitte le mode ${mode}.`,
    story_rejected: (mode) => `La story est rejetée : je quitte le mode ${mode}.`,
    story_deleted: (mode) => `La story est supprimée : je quitte le mode ${mode}.`,
    bug_pushed: (mode, ref) => `La fiche du bug est envoyée${ref ? ` (${ref})` : ""} : je quitte le mode ${mode}.`,
    bug_rejected: (mode) => `La fiche du bug est rejetée : je quitte le mode ${mode}.`,
    bug_deleted: (mode) => `La fiche du bug est supprimée : je quitte le mode ${mode}.`,
  },
};
