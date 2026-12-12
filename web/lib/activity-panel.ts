/*
 * The developer's activity window (owner, 2026-12-12): a floating window beside René's, for an admin only, off by
 * default, that shows the feed (`GET /console/activity`, the console's Activité page) and what the stream pushes live
 * (`GET /activity/stream`: run ends, and René's heard lines). A developer tool: English only, like the console
 * (ADR-025); later it goes away or moves into the console.
 *
 * Pure functions: where the window and its strip sit (`lib/float-window.ts`, René's window's geometry), its stored
 * prefs, the live events merged with the persisted feed, the filter and the unseen count. No React, no DOM, no path
 * aliases: `activity-panel.test.ts` loads it with `node --test`.
 */

import type { ActivityEvent, RunNotice } from "./activity.ts";
import {
  clampPos,
  clampSize,
  cornerPos,
  EDGE,
  expandedSize,
  openFrom,
  parseObject,
  pillPos,
  readPoint,
  readSize,
  SHEET_WIDTH,
  type Point,
  type Rect,
  type Size,
  type Viewport,
} from "./float-window.ts";
import type { Heard } from "./heard.ts";

// ── Words (English: developer UI, ADR-025; never in the product's FR/EN dictionaries) ────────────────────

export const PANEL_WORDS = {
  title: "Activity",
  toggle: "Activity panel",
  toggleHint: "Developer tool: the live activity feed, in a floating window",
  open: "Open the activity window",
  fold: "Fold to the strip",
  move: "Move the activity window",
  resize: "Resize the activity window",
  expand: "Enlarge",
  restore: "Normal size",
  console: "Open the full feed in the console",
  filters: "Show",
  live: "Live",
  offline: "Stream closed",
  unseen: (n: number) => `${n} new since you last opened it`,
  empty: "No activity yet.",
  emptyFiltered: "Nothing here for this filter.",
  heard: "René heard",
} as const;

// ── The window's prefs, one per browser ─────────────────────────────────────────────────────────────

export type PanelMode = "open" | "strip";

export type PanelPrefs = {
  /** Turned on from the account menu (« Activity panel »); off by default. */
  enabled: boolean;
  mode: PanelMode;
  /** The window in its normal size, and where it was put (null: bottom right). */
  size: Size;
  pos: Point | null;
  /** « Enlarge », with its own position. */
  expanded: boolean;
  largePos: Point | null;
  /** Where the strip was dragged (its top-left; null: bottom right). */
  strip: Point | null;
  /** The newest event seen with the window open: the strip counts the ones after it. */
  seenId: number | null;
};

export const PANEL_DEFAULT_SIZE: Size = { width: 440, height: 560 };
export const PANEL_MIN_SIZE: Size = { width: 340, height: 280 };
export const STRIP_FALLBACK: Size = { width: 112, height: 40 }; // the strip's size until it is measured

export const DEFAULT_PANEL_PREFS: PanelPrefs = {
  enabled: false,
  mode: "open",
  size: PANEL_DEFAULT_SIZE,
  pos: null,
  expanded: false,
  largePos: null,
  strip: null,
  seenId: null,
};

/** Stored prefs, read back defensively: anything malformed falls back to the defaults (the panel off). */
export function parsePanelPrefs(raw: string | null): PanelPrefs {
  const value = parseObject(raw);
  if (!value) return DEFAULT_PANEL_PREFS;
  const seen = value.seenId;
  return {
    enabled: value.enabled === true,
    mode: value.mode === "strip" ? "strip" : "open",
    size: readSize(value.size) ?? PANEL_DEFAULT_SIZE,
    pos: readPoint(value.pos),
    expanded: value.expanded === true,
    largePos: readPoint(value.largePos),
    strip: readPoint(value.strip),
    seenId: typeof seen === "number" && Number.isInteger(seen) ? seen : null,
  };
}

// ── Where it sits ───────────────────────────────────────────────────────────────────────────────────

export type PanelLayout = { kind: "strip" } | ({ kind: "window" } & Rect);

/**
 * The room the window may take: the whole viewport, or the part left of the feedback sheet while it is open (when
 * the window fits there at its minimum).
 */
function room(viewport: Viewport, sheetOpen: boolean): Viewport {
  const beside = viewport.width - SHEET_WIDTH;
  return sheetOpen && beside >= PANEL_MIN_SIZE.width + 2 * EDGE ? { width: beside, height: viewport.height } : viewport;
}

function windowSize(prefs: PanelPrefs, expanded: boolean, viewport: Viewport): Size {
  return clampSize(expanded ? expandedSize(viewport) : prefs.size, viewport, PANEL_MIN_SIZE);
}

/** The window's rectangle on this viewport, in its normal or its large size: bottom right until it is moved. */
export function panelRect(prefs: PanelPrefs, viewport: Viewport): Rect {
  const size = windowSize(prefs, prefs.expanded, viewport);
  const pos = (prefs.expanded ? prefs.largePos : prefs.pos) ?? cornerPos(size, viewport, "bottom-right");
  return { ...clampPos(pos, size, viewport), ...size };
}

/**
 * Never over the feedback panel: while it is open, the window is folded to its strip (`foldForSheet` stores the fold,
 * so it stays folded once the panel closes, as if the person had folded it).
 */
export function foldForSheet(prefs: PanelPrefs, sheetOpen: boolean): PanelPrefs {
  return sheetOpen && prefs.mode === "open" ? { ...prefs, mode: "strip" } : prefs;
}

/** Where the window is now: its strip, or the window (never over the open feedback panel). */
export function panelLayout(prefs: PanelPrefs, viewport: Viewport, sheetOpen: boolean): PanelLayout {
  if (foldForSheet(prefs, sheetOpen).mode === "strip") return { kind: "strip" };
  return { kind: "window", ...panelRect(prefs, room(viewport, sheetOpen)) };
}

/** The strip's top-left: where it was dragged (bottom right until then), kept on screen and left of the open sheet. */
export function stripPos(strip: Point | null, size: Size, viewport: Viewport, sheetOpen: boolean): Point {
  return pillPos(strip, size, viewport, sheetOpen, "bottom-right");
}

/** The prefs of the window opening from its strip: both positions recomputed from where the strip is now. */
export function openedFromStrip(prefs: PanelPrefs, strip: Rect, viewport: Viewport): PanelPrefs {
  return {
    ...prefs,
    mode: "open",
    pos: openFrom(strip, windowSize(prefs, false, viewport), viewport),
    largePos: openFrom(strip, windowSize(prefs, true, viewport), viewport),
  };
}

// ── The feed: persisted, and live ───────────────────────────────────────────────────────────────────

/** One event pushed by the stream: a run's end (`notice`), or a line René heard (`after`). */
export type LiveEvent = { kind: "notice"; notice: RunNotice } | { kind: "heard"; heard: Heard };

/** A line of the window: the event (the feed's once it is read back), and René's heard line when the stream sent one. */
export type PanelItem = { event: ActivityEvent; heard: Heard | null; live: boolean };

export const MAX_LIVE = 50; // live events kept until the feed has them (it is refetched on each one)

export const liveId = (live: LiveEvent): number => (live.kind === "notice" ? live.notice.id : live.heard.id);

/**
 * A live event, newest first, kept once: the stream resumes after its last id on a reconnect, but a notice and a
 * heard line may share one (a run that made a bug S1: its notice, then its alarm), so both kinds are kept.
 */
export function addLive(current: readonly LiveEvent[], next: LiveEvent): LiveEvent[] {
  const id = liveId(next);
  if (current.some((l) => l.kind === next.kind && liveId(l) === id)) return [...current];
  return [next, ...current].sort((a, b) => liveId(b) - liveId(a)).slice(0, MAX_LIVE);
}

/** A run's end, as a feed line until the feed has it (whoever launched it: the feed says, the notice does not). */
export function eventOfNotice(notice: RunNotice): ActivityEvent {
  return {
    id: notice.id,
    at: notice.at,
    type: `run.${notice.outcome}`,
    actor: "pipeline",
    username: "",
    run_id: notice.runId,
    thread_id: null,
    refs: [notice.ref],
    data: { graph: notice.graph },
  };
}

/** A heard line's event, as a feed line until the feed has it: the listener's own act, through René's card or not. */
export function eventOfHeard(heard: Heard, username: string): ActivityEvent {
  const data: Record<string, unknown> = {};
  if (heard.operation) data.operation = heard.operation;
  if (heard.status) data.status = heard.status;
  if (heard.planeRef) data.plane_ref = heard.planeRef;
  if (heard.kind === "bug") data.kind = "bug";
  if (heard.priority) data.priority = heard.priority;
  return {
    id: heard.id,
    at: heard.at,
    type: heard.type,
    actor: heard.type === "run.finished" ? "pipeline" : heard.proposed ? "rene" : "po",
    username,
    run_id: null,
    thread_id: null,
    refs: [...heard.refs],
    data,
  };
}

/**
 * The persisted feed and the live events as one list, newest first, each event once: the feed's line wins as soon as
 * it is read back (it knows who and what), the live one shows until then; René's heard line stays with its event.
 */
export function mergeFeed(persisted: readonly ActivityEvent[], live: readonly LiveEvent[], username: string): PanelItem[] {
  const items = new Map<number, PanelItem>();
  for (const event of persisted) items.set(event.id, { event, heard: null, live: false });
  // oldest first, so a notice's line is laid before the heard line that shares its id
  for (const l of [...live].reverse()) {
    const id = liveId(l);
    const known = items.get(id);
    const heard = l.kind === "heard" ? l.heard : (known?.heard ?? null);
    const event = l.kind === "notice" ? eventOfNotice(l.notice) : eventOfHeard(l.heard, username);
    items.set(id, known ? { ...known, heard } : { event, heard, live: true });
  }
  return [...items.values()].sort((a, b) => b.event.id - a.event.id);
}

export const PANEL_FILTERS = ["all", "rene", "me", "runs"] as const;
export type PanelFilter = (typeof PANEL_FILTERS)[number];
export const FILTER_LABELS: Record<PanelFilter, string> = { all: "All", rene: "René", me: "Me", runs: "Runs" };

/**
 * One filter: `rene`, what went through René (a card of his the person accepted, his judgments); `me`, what the
 * signed-in person did by hand; `runs`, the pipeline's runs (started, ended) and what they wrote.
 */
export function matchesFilter(item: PanelItem, filter: PanelFilter, username: string): boolean {
  const { event } = item;
  if (filter === "rene") return event.actor === "rene";
  if (filter === "me") return event.actor === "po" && event.username === username;
  if (filter === "runs") return event.type.startsWith("run.") || event.actor === "pipeline";
  return true;
}

export function filterItems(items: readonly PanelItem[], filter: PanelFilter, username: string): PanelItem[] {
  return items.filter((item) => matchesFilter(item, filter, username));
}

/** The newest event's id, or null when there is none. */
export function newestId(items: readonly PanelItem[]): number | null {
  return items.reduce<number | null>((max, item) => (max === null || item.event.id > max ? item.event.id : max), null);
}

/** The events after the last one seen with the window open (none before a first look: `seenId` null). */
export function unseenCount(items: readonly PanelItem[], seenId: number | null): number {
  if (seenId === null) return 0;
  return items.filter((item) => item.event.id > seenId).length;
}

/** The strip's count as it prints: « 99+ » past 99. */
export function countLabel(count: number): string {
  return count > 99 ? "99+" : String(count);
}
