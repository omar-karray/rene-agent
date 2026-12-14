"use client";

/*
 * René at work on each object (R7, ADR-126), React's side of `lib/live-work.ts`: one memory for the whole page, one
 * stream filling it, the hooks the screens read it with. The data layer only: the screens choose how it looks.
 *
 * `LiveWorkStream`, mounted once in the product shell, reads `GET /live/work` (the objects worked on now, the results
 * of the last 30 s), then follows `GET /live/stream?after=` from that snapshot's last row, so nothing falls between
 * the two (the reducer is idempotent per object: an overlap changes nothing). The browser resumes a dropped stream
 * with `Last-Event-ID`. Results expire as the API's window does (`RECENT_MS`), one timer for the next expiry.
 */

import { useEffect, useSyncExternalStore } from "react";
import { useT } from "@/components/locale";
import { api } from "@/lib/api";
import {
  applySnapshot,
  applyWork,
  draftsOf,
  EMPTY_WORK,
  LIVE_WORK_STREAM_URL,
  nextExpiry,
  parseWorkEvent,
  pruneWork,
  workLine,
  workOn,
  type DraftKind,
  type DraftWork,
  type LiveWorkState,
  type ObjectWork,
  type WorkKind,
} from "@/lib/live-work";

let state: LiveWorkState = EMPTY_WORK;
const listeners = new Set<() => void>();
let timer: ReturnType<typeof setTimeout> | null = null;

function emit() {
  for (const l of listeners) l();
}

function schedulePrune() {
  if (timer !== null) clearTimeout(timer);
  timer = null;
  const at = nextExpiry(state);
  if (at === null) return;
  timer = setTimeout(() => {
    timer = null;
    update(pruneWork(state, Date.now()));
  }, Math.max(0, at - Date.now()) + 50);
}

function update(next: LiveWorkState) {
  if (next !== state) {
    state = next;
    emit();
  }
  schedulePrune();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/**
 * The one stream: the snapshot, then every new row. Call it once (the product shell does, `LiveWorkStream`); the
 * screens read with `useReneOn` / `useReneDrafts`. Returns the whole state, for a view that lists everything.
 */
export function useLiveWork(): LiveWorkState {
  useEffect(() => {
    let source: EventSource | null = null;
    let closed = false;
    const heard = (message: Event) => {
      if (!(message instanceof MessageEvent) || typeof message.data !== "string") return;
      const row = parseWorkEvent(message.data);
      if (row !== null) update(applyWork(state, row));
    };
    const follow = () => {
      if (closed) return;
      const after = state.lastId > 0 ? `?after=${state.lastId}` : "";
      source = new EventSource(`${LIVE_WORK_STREAM_URL}${after}`);
      source.addEventListener("work", heard);
    };
    api
      .liveWork()
      .then((snapshot) => update(pruneWork(applySnapshot(state, snapshot), Date.now())))
      .catch(() => undefined) // no snapshot: the stream alone, from now
      .finally(follow);
    return () => {
      closed = true;
      source?.removeEventListener("work", heard);
      source?.close();
    };
  }, []);
  return useSyncExternalStore(subscribe, () => state, () => EMPTY_WORK);
}

/** Mounted once in the product shell: the page's one work stream. Renders nothing. */
export function LiveWorkStream() {
  useLiveWork();
  return null;
}

/** What René is doing, or just did, to one object: null when nothing (or no id yet). */
export function useReneOn(kind: WorkKind, id: number | null | undefined): ObjectWork | null {
  return useSyncExternalStore(
    subscribe,
    () => (id == null ? null : workOn(state, kind, id)),
    () => null,
  );
}

const NO_DRAFTS: readonly DraftWork[] = [];
const draftsCache = new Map<DraftKind, { from: LiveWorkState; drafts: readonly DraftWork[] }>();

/** The list one state gives, the same array until the state changes (a snapshot must be stable). */
function cachedDrafts(kind: DraftKind): readonly DraftWork[] {
  const held = draftsCache.get(kind);
  if (held !== undefined && held.from === state) return held.drafts;
  const found = draftsOf(state, kind);
  const drafts = found.length === 0 ? NO_DRAFTS : found;
  draftsCache.set(kind, { from: state, drafts });
  return drafts;
}

/** The requests or themes René is writing, before they have an id, oldest first: a list shows them being written. */
export function useReneDrafts(kind: DraftKind): readonly DraftWork[] {
  return useSyncExternalStore(
    subscribe,
    () => cachedDrafts(kind),
    () => NO_DRAFTS,
  );
}

/** The line a mark shows for a piece of work, in the PO's language: the step while it runs, then what it found. */
export function useWorkLine(work: Pick<ObjectWork, "step" | "phase" | "outcome"> | null): string | null {
  const t = useT();
  return work === null ? null : workLine(work, t.live);
}
