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
};
