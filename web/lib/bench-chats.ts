/**
 * The workbench's chats (round 9, owner 2026-12-11: « Chat A, Chat B, also Chat C and a 4th chat »): pure helpers, so
 * `node --test` runs lib/bench-chats.test.ts without React.
 *
 * Up to four chats, A to D, each showing one session of the set (one session, one chat). A chat's letter is its
 * identity: its place in the row and its colour (`--slot-a` … `--slot-d`, the same four as Results' compared sessions,
 * validated together in light and dark), kept when another chat closes. A new chat takes the first free letter; a fifth
 * is refused. The colour never carries the identity alone: « Chat A » is always written beside it.
 */
import { SLOTS, type Slot } from "./bench-workbench.ts";

/** Each chat's session; null: the chat is closed. */
export type ChatIds = Record<Slot, number | null>;

export const NO_CHATS: ChatIds = { a: null, b: null, c: null, d: null };

/** A chat's identity colour, by its letter (the CSS variables of app/globals.css). */
export const SLOT_COLOR: Record<Slot, string> = {
  a: "var(--slot-a)",
  b: "var(--slot-b)",
  c: "var(--slot-c)",
  d: "var(--slot-d)",
};

/** The open chats, in their letters' order. */
export function openSlots(ids: ChatIds): Slot[] {
  return SLOTS.filter((slot) => ids[slot] !== null);
}

/** The letter a new chat takes; null: four are open. */
export function freeSlot(ids: ChatIds): Slot | null {
  return SLOTS.find((slot) => ids[slot] === null) ?? null;
}

export type Opened = { ids: ChatIds; slot: Slot } | { refused: "full" | "open"; slot: Slot | null };

/**
 * `session` opened in a chat: `into` (a chat whose session changes, or a free letter picked), else the first free
 * letter. Refused when four are open (« full ») or when a chat already shows it (« open », naming that chat).
 */
export function openChat(ids: ChatIds, session: number, into?: Slot): Opened {
  const already = SLOTS.find((slot) => ids[slot] === session);
  if (already) return { refused: "open", slot: already };
  const slot = into ?? freeSlot(ids);
  if (slot === null) return { refused: "full", slot: null };
  return { ids: { ...ids, [slot]: session }, slot };
}

/** The chat closed: its letter is free again, the others keep theirs. */
export function closeChat(ids: ChatIds, slot: Slot): ChatIds {
  return { ...ids, [slot]: null };
}

/** The chat in front once `closed` closes (`open`: the chats open before): its next neighbour, else the one before. */
export function focusAfterClose(open: readonly Slot[], focus: Slot | null, closed: Slot): Slot | null {
  if (focus !== closed) return focus;
  const at = open.indexOf(closed);
  const rest = open.filter((slot) => slot !== closed);
  return rest[at] ?? rest[at - 1] ?? null;
}
