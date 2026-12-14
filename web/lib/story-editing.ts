/**
 * Which stories the side panel edits now, shared by the panel and the chat's story card (board 7): the card's
 * « Modifier » asks the panel to open in edit mode (`requestEdit`, taken once by the panel as it mounts), and while
 * the panel edits, the card folds to its head with « En modification » and « Ouvrir le panneau » (`editingNow`). A
 * panel already open on the story hears the ask (`askedNow`) and enters edit mode at once.
 * Only the PO's click opens or closes the panel: this store never does either.
 *
 * A tiny external store for `useSyncExternalStore`; no React here, so `node --test` reads it as it is
 * (story-editing.test.ts).
 */

let asked: ReadonlySet<number> = new Set();
let editing: ReadonlySet<number> = new Set();
const listeners = new Set<() => void>();

const tell = () => listeners.forEach((l) => l());

/** The card's « Modifier »: the panel about to open on this story opens in edit mode. */
export function requestEdit(storyId: number): void {
  if (asked.has(storyId)) return;
  asked = new Set([...asked, storyId]);
  tell(); // a panel already open on this story enters edit mode too
}

/** The panel, once mounted: whether a card asked for edit mode on this story (the ask is used up). */
export function takeEditRequest(storyId: number): boolean {
  if (!asked.has(storyId)) return false;
  asked = new Set([...asked].filter((id) => id !== storyId));
  tell();
  return true;
}

/** The stories a card asked to edit, not yet taken (a new set at each change: a snapshot). */
export function askedNow(): ReadonlySet<number> {
  return asked;
}

/** The panel enters or leaves edit mode on a story. */
export function setEditing(storyId: number, on: boolean): void {
  if (editing.has(storyId) === on) return;
  const next = new Set(editing);
  if (on) next.add(storyId);
  else next.delete(storyId);
  editing = next;
  tell();
}

export function subscribeEditing(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** The stories the panel edits now (a new set at each change: a snapshot). */
export function editingNow(): ReadonlySet<number> {
  return editing;
}
