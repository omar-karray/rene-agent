/**
 * The live changes' memory for the whole page (lib/live-changes.ts): one store, filled by the change hooks
 * (`lib/changes.ts`), a proposal card's answer (chat/proposal-card.tsx) and the activity stream
 * (`_components/live/live-stream.tsx`); read by every text and row that follows a change (`_components/live/`). It
 * also keeps the pace René last wrote at in the chat, so a rewrite on a page is typed at the same pace.
 */
import { useSyncExternalStore } from "react";
import type { ChangeView, ProposalView } from "./changes";
import type { Heard } from "./heard";
import {
  draftsOfChange,
  draftsOfHeard,
  draftsOfProposal,
  EMPTY_MEMORY,
  nextExpiry,
  prune,
  remember,
  type LiveDraft,
  type LiveEntry,
  type LiveMemory,
  type LiveSource,
} from "./live-changes";
import { DEFAULT_RATE, clampRate } from "./reveal";

let memory: LiveMemory = EMPTY_MEMORY;
let rate = DEFAULT_RATE;
const listeners = new Set<() => void>();
let timer: ReturnType<typeof setTimeout> | null = null;

function emit() {
  for (const l of listeners) l();
}

/** Drops what expired when it expires, so a text's snapshot never holds a stale entry for long. */
function schedulePrune() {
  if (timer !== null) clearTimeout(timer);
  timer = null;
  const at = nextExpiry(memory);
  if (at === null) return;
  timer = setTimeout(() => {
    const next = prune(memory, Date.now());
    if (next !== memory) {
      memory = next;
      emit();
    }
    schedulePrune();
  }, Math.max(0, at - Date.now()) + 20);
}

function rememberDrafts(drafts: readonly LiveDraft[], source: LiveSource) {
  if (drafts.length === 0) return;
  const next = remember(memory, drafts, source, Date.now());
  if (next === memory) return;
  memory = next;
  emit();
  schedulePrune();
}

/** A change the page applied (a rename, an operation, an undo). */
export function rememberChange(view: ChangeView): void {
  rememberDrafts(draftsOfChange(view), "page");
}

/** A proposal the PO just applied, René's words or theirs. */
export function rememberProposal(view: ProposalView): void {
  rememberDrafts(draftsOfProposal(view), "page");
}

/** A change heard on the stream; `proposal`: the card it answered, read to know whose words. */
export function rememberHeard(heard: Heard, proposal?: ProposalView | null): void {
  rememberDrafts(draftsOfHeard(heard, proposal), "stream");
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
const snapshot = () => memory.entries;
const serverSnapshot = (): readonly LiveEntry[] => EMPTY_MEMORY.entries;

/** The fresh entries, newest last. */
export function useLiveEntries(): readonly LiveEntry[] {
  return useSyncExternalStore(subscribe, snapshot, serverSnapshot);
}

/** The pace René last wrote at in the chat (characters a second): chat-thread.tsx sets it as it measures. */
export function setWritingRate(next: number): void {
  rate = clampRate(next);
}

export function writingRate(): number {
  return rate;
}

/** The clock entries are dated by: a text's mount time, compared with theirs. */
export function liveNow(): number {
  return Date.now();
}
