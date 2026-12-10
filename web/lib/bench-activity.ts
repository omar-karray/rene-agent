/**
 * What the bench runs now (TC.34 part 4), as the console reads it: the shape of `GET /console/bench/activity`
 * (api/app/bench/runner.py, `BenchRunner.activity`) and the pure helpers behind the bench's dots. Each active session
 * with its set and its turns queued and running (a session is one model, ADR-120); a launch from `make eval-assistant`
 * shows the same way. Every number is the API's; here only summing, wording and which session to follow. No network,
 * no DOM: `node --test` runs lib/bench-activity.test.ts.
 */

export type Activity = { queued: number; running: number };
export type SessionActivity = { session_id: number; set_id: string; queued?: number; running?: number };
/** Green, pulsing: a turn runs; orange, steady: turns only wait. */
export type DotState = "running" | "queued";

export const IDLE: Activity = { queued: 0, running: 0 };

/** Several sessions added up (a set's sessions, for its row in the set picker). */
export function combined(sessions: readonly SessionActivity[]): Activity {
  return sessions.reduce<Activity>(
    (out, s) => ({ queued: out.queued + (s.queued ?? 0), running: out.running + (s.running ?? 0) }),
    IDLE,
  );
}

export function ofSet(all: readonly SessionActivity[], setId: string): Activity {
  return combined(all.filter((s) => s.set_id === setId));
}

export function ofSession(all: readonly SessionActivity[], sessionId: number | null): Activity {
  return combined(all.filter((s) => s.session_id === sessionId));
}

/** Running wins: a session with one turn running and others waiting is green. Null: idle, no dot. */
export function dotState(activity: Activity): DotState | null {
  if (activity.running > 0) return "running";
  if (activity.queued > 0) return "queued";
  return null;
}

/** « 2 running · 5 queued », the dot's label and tooltip; null when idle. */
export function activityText(activity: Activity): string | null {
  const parts = [
    activity.running > 0 ? `${activity.running} running` : null,
    activity.queued > 0 ? `${activity.queued} queued` : null,
  ].filter((p): p is string => p !== null);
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
