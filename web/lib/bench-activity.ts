/**
 * What the bench runs now (TC.34 part 4), as the console reads it: the shape of `GET /console/bench/activity`
 * (api/app/bench/runner.py, `BenchRunner.activity`) and the pure helpers behind the bench's dots. Each active session
 * with its set and, per chat, its turns queued and running; a launch from `make eval-assistant` shows the same way.
 * Every number is the API's; here only summing, wording and which session to follow. No network, no DOM: `node --test`
 * runs lib/bench-activity.test.ts.
 */

export type ActivitySlot = "a" | "b";
export const ACTIVITY_SLOTS: readonly ActivitySlot[] = ["a", "b"];
export type ChatActivity = { queued: number; running: number };
export type ChatsActivity = Record<ActivitySlot, ChatActivity>;
export type SessionActivity = { session_id: number; set_id: string; slots: ChatsActivity };
/** Green, pulsing: a turn runs; orange, steady: turns only wait. */
export type DotState = "running" | "queued";

const idle = (): ChatsActivity => ({ a: { queued: 0, running: 0 }, b: { queued: 0, running: 0 } });

/** The chats of several sessions added up (a set's sessions, for its row in the set picker). */
export function combined(sessions: readonly SessionActivity[]): ChatsActivity {
  const out = idle();
  for (const s of sessions) {
    for (const slot of ACTIVITY_SLOTS) {
      out[slot].queued += s.slots[slot].queued;
      out[slot].running += s.slots[slot].running;
    }
  }
  return out;
}

export function ofSet(all: readonly SessionActivity[], setId: string): ChatsActivity {
  return combined(all.filter((s) => s.set_id === setId));
}

export function ofSession(all: readonly SessionActivity[], sessionId: number | null): ChatsActivity {
  return combined(all.filter((s) => s.session_id === sessionId));
}

/** One chat only (a deck's header): the other chat counts nothing. */
export function onlySlot(chats: ChatsActivity, slot: ActivitySlot): ChatsActivity {
  return { ...idle(), [slot]: chats[slot] };
}

/** Running wins: a session with one turn running and others waiting is green. Null: idle, no dot. */
export function dotState(chats: ChatsActivity): DotState | null {
  if (ACTIVITY_SLOTS.some((s) => chats[s].running > 0)) return "running";
  if (ACTIVITY_SLOTS.some((s) => chats[s].queued > 0)) return "queued";
  return null;
}

/** « Running: 2 in A, 1 in B · Queued: 5 in B », the dot's label and tooltip; null when idle. */
export function activityText(chats: ChatsActivity): string | null {
  const part = (what: string, key: keyof ChatActivity) => {
    const counts = ACTIVITY_SLOTS.filter((s) => chats[s][key] > 0).map((s) => `${chats[s][key]} in ${s.toUpperCase()}`);
    return counts.length ? `${what}: ${counts.join(", ")}` : null;
  };
  const parts = [part("Running", "running"), part("Queued", "queued")].filter((p): p is string => p !== null);
  return parts.length ? parts.join(" · ") : null;
}

/** The set's active sessions, by id. */
export function activeSessions(all: readonly SessionActivity[], setId: string): number[] {
  return all
    .filter((s) => s.set_id === setId)
    .map((s) => s.session_id)
    .sort((x, y) => x - y);
}

/** The session the workbench follows when the PO has not picked one: the newest of the set's sessions that became
 * active since the last reading, unless it is the one in view. `before` null: the first reading, a baseline (the page
 * does not jump on opening). */
export function sessionToFollow(before: readonly number[] | null, now: readonly number[], inView: number | null): number | null {
  if (before === null) return null;
  const started = now.filter((id) => !before.includes(id) && id !== inView);
  return started.length ? Math.max(...started) : null;
}

/** The session list is read again when a session of the set is active but not listed (a terminal launch opened it), or
 * one listed stopped being active (its answers moved). */
export function listIsStale(before: readonly number[] | null, now: readonly number[], listed: readonly number[]): boolean {
  return now.some((id) => !listed.includes(id)) || (before ?? []).some((id) => !now.includes(id));
}
