/**
 * « Follow » in the question workbench (TC.34 part 4; owner, round 9 of 2026-12-11): pure functions only, so `node --test` runs lib/bench-follow.test.ts without a browser.
 *
 * Each chat has its own Follow, on by default. While its session runs, the question running there (the API's
 * `pending: "running"`, read from `GET …/sessions/{id}` every second while the session works) becomes the
 * workbench's selection: the list's row, the question's panel and the chats all move to it, alone or in conversation.
 * A PO's own pick of another question while a run goes on turns Follow off in the chats that run (the run goes on);
 * Follow back on jumps to the question running now; the run ending leaves the last one shown. Each of the (up to four)
 * chats follows its own session's run in its own thread; with several following runs, the selection follows the first
 * open chat in the row's order (A, then B…).
 */
import { SLOTS, type Slot, type WorkQuestion } from "./bench-workbench.ts";

export type FollowOn = Record<Slot, boolean>;
export type Running = Record<Slot, string | null>;

/** The question running now in `slot`'s session (its turn started); null when none runs there. */
export function runningIn(questions: readonly WorkQuestion[], slot: Slot): string | null {
  return questions.find((q) => q.chats[slot].pending === "running")?.id ?? null;
}

/** Each chat's running question. */
export function runningNow(questions: readonly WorkQuestion[], slots: readonly Slot[]): Running {
  const out = Object.fromEntries(SLOTS.map((slot) => [slot, null])) as Running;
  for (const slot of slots) out[slot] = runningIn(questions, slot);
  return out;
}

/** The chat whose run moves the selection: the first open chat (in letter order) that follows and runs a question. */
export function leadChat(visible: readonly Slot[], on: FollowOn, running: Running): Slot | null {
  return visible.find((slot) => on[slot] && running[slot] !== null) ?? null;
}

/** Where Follow takes the selection now: the lead chat's running question when it is not selected yet; null: stay. */
export function followTarget(current: string | null, visible: readonly Slot[], on: FollowOn, running: Running): string | null {
  const lead = leadChat(visible, on, running);
  const target = lead === null ? null : running[lead];
  return target !== null && target !== current ? target : null;
}

/** The PO picks `id` by hand: a chat that follows a run of another question stops following (its run goes on). A
 * chat that runs nothing keeps Follow on, ready for its next run; picking the question running keeps it on too. */
export function followAfterPick(on: FollowOn, running: Running, id: string): FollowOn {
  const off = (slot: Slot) => on[slot] && running[slot] !== null && running[slot] !== id;
  return Object.fromEntries(SLOTS.map((slot) => [slot, on[slot] && !off(slot)])) as FollowOn;
}
