/**
 * The marked field's own undo and redo (⌘Z, ⇧⌘Z inside the field): the field redraws its runs as the text changes,
 * which clears the browser's own history, so it keeps one. Typing coalesces into one step until a pause, a space,
 * or a change of sort (typing, deleting, anything else); undo and redo restore the text and the caret. Pure.
 */

export type Snapshot = { value: string; caret: number };
export type EditSort = "insert" | "delete" | "other";

export type History = {
  past: readonly Snapshot[];
  present: Snapshot;
  future: readonly Snapshot[];
  /** The last recorded edit's sort and time (ms), for coalescing; null after an undo or a redo. */
  last: { sort: EditSort; at: number } | null;
};

/** Typing paused this long starts a new step. */
export const COALESCE_MS = 1000;
/** Steps kept back. */
export const MAX_STEPS = 200;

export function startHistory(present: Snapshot): History {
  return { past: [], present, future: [], last: null };
}

/**
 * The history after an edit: `next` becomes the present. The step merges into the previous one when it is the same
 * sort of typing or deleting, soon after; a typed space closes the step it ends (a word is a step).
 */
export function record(history: History, next: Snapshot, sort: EditSort, at: number): History {
  if (next.value === history.present.value) return { ...history, present: next };
  const { last } = history;
  const typedSpace = sort === "insert" && /\s$/.test(next.value.slice(0, next.caret));
  const merges = last !== null && sort !== "other" && last.sort === sort && at - last.at < COALESCE_MS;
  const past = merges ? history.past : [...history.past, history.present].slice(-MAX_STEPS);
  return { past, present: next, future: [], last: typedSpace ? null : { sort, at } };
}

export function undo(history: History): History {
  const previous = history.past.at(-1);
  if (!previous) return history;
  return { past: history.past.slice(0, -1), present: previous, future: [history.present, ...history.future], last: null };
}

export function redo(history: History): History {
  const [following, ...rest] = history.future;
  if (!following) return history;
  return { past: [...history.past, history.present], present: following, future: rest, last: null };
}
