/**
 * The chat's story card asks the side panel to edit a story (« Modifier », board 7): there is no edit mode any more
 * (each field has its own pencil, ADR-127 rule 5), so the ask puts the focus on the story's first pencil, its title's,
 * in the panel the card opens (`requestEdit`, taken once by the panel as it mounts, `takeEditRequest`). A panel already
 * open on the story hears the ask (`askedNow`) and takes it at once.
 * Only the PO's click opens or closes the panel: this store never does either.
 *
 * A tiny external store for `useSyncExternalStore`; no React here, so `node --test` reads it as it is
 * (story-editing.test.ts).
 */

let asked: ReadonlySet<number> = new Set();
const listeners = new Set<() => void>();

const tell = () => listeners.forEach((l) => l());

/** The card's « Modifier »: the panel about to open on this story puts the focus on its first pencil. */
export function requestEdit(storyId: number): void {
  if (asked.has(storyId)) return;
  asked = new Set([...asked, storyId]);
  tell(); // a panel already open on this story takes it too
}

/** The panel, once mounted: whether a card asked to edit this story (the ask is used up). */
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

export function subscribeEditAsks(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
