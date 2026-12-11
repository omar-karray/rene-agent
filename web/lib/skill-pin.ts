/**
 * The skill's pin (rev 2 layer 5, plan L6.4), a STUB until the API keeps it. A pinned skill stops René's switch, never
 * his work: the chip's pin sets it, the thread's focus carries it.
 *
 * The route the API builder of layer 5 adds (not here: this lane changes no API):
 *   `PATCH /assistant/threads/{id}/skill {pinned: bool}` → 200 the focus, whose `FocusView` gains `pinned: bool`
 *   (false outside a skill; a new skill starts unpinned); 404 unknown thread or no skill; 409 while a turn runs.
 * Until then the pin lives in this tab only, by thread and skill: it holds while the same skill runs, and a focus the
 * API sends with its own `pinned` wins. When the route lands, `pinSkill` calls it and `withPin` goes.
 *
 * No React: `node --test` reads it as it is (lib/skill-pin.test.ts).
 */

import type { ThreadFocus } from "./assistant";

/** thread id → the skill pinned in it (this tab only). */
const PINS = new Map<string, string>();

/** The focus with its pin: the API's when it sends one, else the stub's for the skill now running. */
export function withPin(threadId: string, focus: ThreadFocus): ThreadFocus {
  if (focus.pinned !== undefined) return focus;
  return { ...focus, pinned: focus.skill !== null && PINS.get(threadId) === focus.skill.name };
}

/** STUB of `PATCH /assistant/threads/{id}/skill {pinned}`: answers the focus as the route will, from `current`. */
export async function pinSkill(threadId: string, pinned: boolean, current: ThreadFocus): Promise<ThreadFocus> {
  if (current.skill === null) throw new Error("no skill to pin"); // the route's 404
  if (pinned) PINS.set(threadId, current.skill.name);
  else PINS.delete(threadId);
  return { ...current, pinned };
}
