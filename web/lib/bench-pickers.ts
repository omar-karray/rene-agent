/**
 * The bench's session pickers (Questions › bench, owner 2026-12-09: « I do not have a dropdown to select sets and
 * sessions? only text to write? »). Results and Comparison read sessions by id; these helpers turn what the PO picks
 * (a set, its sessions, a chat) into exactly what the typed fields already accept, so the two ways in stay one:
 *
 * - Results: the sessions ticked, across sets, kept as chips (`asPicked`, `toggled`, `without`), read as their ids
 *   (`pickedIds`).
 * - Comparison: one side from a session and a chat (`sideOf`), the string `parseSide` reads (« 138 », « 138:a »).
 *
 * Pure, typed on the few fields they need (the API's `Session` fits), so `node --test` runs lib/bench-pickers.test.ts.
 */

export type PickerSlot = "a" | "b";
const SLOTS: readonly PickerSlot[] = ["a", "b"];

/** The fields of a bench session (`GET /console/bench/sessions`) the pickers read. */
export type PickableSession = {
  id: number;
  set_id: string;
  name: string;
  created_at: string;
  answers: number;
  models: Partial<Record<PickerSlot, string[]>>;
};

/** A session the PO ticked for Results: enough to show its chip without its set's list loaded. */
export type PickedSession = { id: number; set_id: string; name: string };

/** Newest first, the order a PO looks for « the run I just made »; ties (one launch's repeats) by id, newest first. */
export function newestFirst<T extends Pick<PickableSession, "id" | "created_at">>(sessions: readonly T[]): T[] {
  const at = (s: T) => Date.parse(s.created_at) || 0;
  return [...sessions].sort((x, y) => at(y) - at(x) || y.id - x.id);
}

const byId = (list: PickedSession[]) => list.sort((x, y) => x.id - y.id);

/** Tick or untick one session. The chips stay in id order whatever the order of the clicks, so a selection made
 * across several sets reads the same way as the typed « 112, 113, 114 ». */
export function toggled(picked: readonly PickedSession[], s: PickedSession): PickedSession[] {
  return picked.some((p) => p.id === s.id)
    ? picked.filter((p) => p.id !== s.id)
    : byId([...picked, { id: s.id, set_id: s.set_id, name: s.name }]);
}

/** The sessions Results reads now (`selection.sessions`), as chips: the picker opens on them, as « Edit this
 * selection » fills the typed field with them. One chip per session, in id order. */
export function asPicked(refs: readonly { session_id: number; set_id: string; name: string }[]): PickedSession[] {
  const seen = new Map(refs.map((r) => [r.session_id, { id: r.session_id, set_id: r.set_id, name: r.name }]));
  return byId([...seen.values()]);
}

/** A chip removed. */
export function without(picked: readonly PickedSession[], id: number): PickedSession[] {
  return picked.filter((p) => p.id !== id);
}

/** What Results reads: the ids, as `parseSessionIds` would return them for the same sessions typed. */
export function pickedIds(picked: readonly PickedSession[]): number[] {
  return picked.map((p) => p.id);
}

/** The chats a session actually used (its `models` keys with at least one model), A then B: a side can only be a deck
 * that holds answers. */
export function chatsOf(s: Pick<PickableSession, "models">): PickerSlot[] {
  return SLOTS.filter((slot) => (s.models[slot]?.length ?? 0) > 0);
}

/** One side of the Comparison as the API and `parseSide` read it: « 138 » (every answer of the session, both chats)
 * or « 138:a » (one chat's deck). */
export function sideOf(sessionId: number, slot: PickerSlot | null): string {
  return slot === null ? String(sessionId) : `${sessionId}:${slot}`;
}

/** « 12 answers », « 1 answer », « no answer yet ». */
export function answersLine(n: number): string {
  return n === 0 ? "no answer yet" : `${n} ${n === 1 ? "answer" : "answers"}`;
}
