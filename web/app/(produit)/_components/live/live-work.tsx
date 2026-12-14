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

import { useEffect, useRef, useSyncExternalStore } from "react";
import { useQueryClient, type QueryKey } from "@tanstack/react-query";
import { useT } from "@/components/locale";
import { api } from "@/lib/api";
import {
  applySnapshot,
  applyWork,
  draftsOf,
  EMPTY_WORK,
  graphsAtWork,
  judgingOf,
  savedDraftsOf,
  LIVE_WORK_STREAM_URL,
  nextExpiry,
  parseWorkEvent,
  pruneWork,
  workLine,
  storyDraftingOf,
  workOn,
  type DraftKind,
  type DraftWork,
  type LiveWorkState,
  type ObjectWork,
  type SavedDraft,
  type WorkKind,
  type WorkRow,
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

/** Who hears each new row of the stream as it comes (a screen that reads its data again on some of them). */
const rowListeners = new Set<(row: WorkRow) => void>();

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
      if (row === null) return;
      update(applyWork(state, row));
      for (const l of rowListeners) l(row);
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

/** René writing a story for one request now (its draft, then its next steps): null when nothing under way. */
export function useStoryDrafting(requestId: number | null | undefined): ObjectWork | null {
  return useSyncExternalStore(
    subscribe,
    () => (requestId == null ? null : storyDraftingOf(state, requestId)),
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

const NO_SAVED: readonly SavedDraft[] = [];
const savedCache = new Map<DraftKind, { from: LiveWorkState; saved: readonly SavedDraft[] }>();

/** The requests, themes or stories a save just made from René's drafts (30 s): a list bridges them until it refetches. */
export function useReneSaved(kind: DraftKind): readonly SavedDraft[] {
  return useSyncExternalStore(
    subscribe,
    () => {
      const held = savedCache.get(kind);
      if (held !== undefined && held.from === state) return held.saved;
      const found = savedDraftsOf(state, kind);
      const saved = found.length === 0 ? NO_SAVED : found;
      savedCache.set(kind, { from: state, saved });
      return saved;
    },
    () => NO_SAVED,
  );
}

/** A feedback's needs being judged now: how many, and since when (ms); null when none. */
export function useJudging(feedbackId: number): { needs: number; since: number } | null {
  const told = useSyncExternalStore(
    subscribe,
    () => {
      const j = judgingOf(state, feedbackId);
      return j === null ? "" : `${j.needs}:${j.since}`;
    },
    () => "",
  );
  if (told === "") return null;
  const [needs, since] = told.split(":").map(Number);
  return { needs, since };
}

const NO_GRAPHS: ReadonlySet<string> = new Set();
let graphsCache: { from: LiveWorkState; graphs: ReadonlySet<string> } | null = null;

/** The graphs with work on screen now (a step going on, or a result of the last 30 s): a nav tab marks its run. */
export function useGraphsAtWork(): ReadonlySet<string> {
  return useSyncExternalStore(
    subscribe,
    () => {
      if (graphsCache?.from === state) return graphsCache.graphs;
      const found = graphsAtWork(state);
      const graphs = found.size === 0 ? NO_GRAPHS : found;
      graphsCache = { from: state, graphs };
      return graphs;
    },
    () => NO_GRAPHS,
  );
}

/**
 * The queries a screen reads again when rows it cares about come (a reading saved, a request saved): at most once per
 * `throttleMs`, after the first such row (the rows of a tick come together). From the stream, never a poll.
 */
export function useRefetchOnWork(matches: (row: WorkRow) => boolean, queryKeys: readonly QueryKey[], throttleMs = 1500) {
  const queryClient = useQueryClient();
  const latest = useRef({ matches, queryKeys });
  useEffect(() => {
    latest.current = { matches, queryKeys };
  });
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    const heard = (row: WorkRow) => {
      if (timer !== null || !latest.current.matches(row)) return;
      timer = setTimeout(() => {
        timer = null;
        for (const queryKey of latest.current.queryKeys) void queryClient.invalidateQueries({ queryKey });
      }, throttleMs);
    };
    rowListeners.add(heard);
    return () => {
      rowListeners.delete(heard);
      if (timer !== null) clearTimeout(timer);
    };
  }, [queryClient, throttleMs]);
}
