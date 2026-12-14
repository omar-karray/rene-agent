/**
 * Flux as the PO's inbox (design-2/flux/spec.md, the owner's picks of 2026-12-12): the pure rules behind the feed's
 * views, its « Filtres » menu and chips, the row's two marks and its need chips, its relative time, the keyboard's
 * cursor and selection, and the layout the PO picks. No clock, no DOM, no fetch: the callers pass the time and the rows. `node --test` runs
 * this file as is: its imports name their files whole, or are types.
 */
import type { MarkState } from "../components/kit/panel/state-mark";
import { feedbackState, type ReneState } from "./feedback-panel.ts"; // with its extension: `node --test` loads it
import type { FeedFilters, FeedItem, FeedNeed, Period, RequestLink } from "./flux";
import type { Channel, FeedbackKind, Resolution, Segment } from "./product";

// ── Views and filters (spec § 3) ────────────────────────────────────────────────────────────────────

/** The quick views, in the bar's order: « À lire », « Non analysés », « Analysés », « Signalés », « Tous ». */
export const FEED_VIEWS = ["to_read", "unanalysed", "analysed", "flagged", "all"] as const;
export type FeedView = (typeof FEED_VIEWS)[number];
/** The default view: « Tous », today's list on arrival (the unread rows stand out by their dot). */
export const DEFAULT_VIEW: FeedView = "all";

/** René's state as the menu filters it (R0 to R4: `analysis/guided/states.py`'s `analysis_state`). */
export const ANALYSIS_STATES = ["unread", "pending", "partial", "analysed", "excluded"] as const;
export type AnalysisState = (typeof ANALYSIS_STATES)[number];

/** A stored kind, or « Mixte »: open needs of both kinds. */
export type KindFilter = FeedbackKind | "mixed";
/** The kinds the menu lists first, as the boards do; the others follow when some feedback carries them. */
export const LEAD_KINDS: readonly KindFilter[] = ["feature_request", "bug", "mixed"];

export type Tristate = boolean | null;

/** Every filter of the menu cleared, the view kept (« Effacer les filtres »: the PO stays in their view). */
export function clearFilters(f: FeedFilters): FeedFilters {
  return { ...f, q: "", channels: [], kinds: [], analysis: [], segments: [], days: null, linked: null, inPlane: null, s1: false, backlogItem: null };
}

/** An applied filter, as one removable chip (« Canal : E-mail × »). `value` is a key the caller words. */
export type Chip =
  | { field: "channel"; value: Channel }
  | { field: "kind"; value: KindFilter }
  | { field: "analysis"; value: AnalysisState }
  | { field: "segment"; value: Segment }
  | { field: "period"; value: Period }
  | { field: "linked"; value: boolean }
  | { field: "inPlane"; value: boolean }
  | { field: "s1"; value: true };

/** The chips of the menu's filters, in the menu's order (the search and the work-item filter have their own place). */
export function chipsOf(f: FeedFilters): Chip[] {
  return [
    ...f.analysis.map((value) => ({ field: "analysis", value }) as const),
    ...f.channels.map((value) => ({ field: "channel", value }) as const),
    ...f.kinds.map((value) => ({ field: "kind", value }) as const),
    ...(f.days ? [{ field: "period", value: f.days } as const] : []),
    ...f.segments.map((value) => ({ field: "segment", value }) as const),
    ...(f.linked !== null ? [{ field: "linked", value: f.linked } as const] : []),
    ...(f.inPlane !== null ? [{ field: "inPlane", value: f.inPlane } as const] : []),
    ...(f.s1 ? [{ field: "s1", value: true } as const] : []),
  ];
}

/** The filters without one chip. */
export function withoutChip(f: FeedFilters, chip: Chip): FeedFilters {
  switch (chip.field) {
    case "channel":
      return { ...f, channels: f.channels.filter((c) => c !== chip.value) };
    case "kind":
      return { ...f, kinds: f.kinds.filter((k) => k !== chip.value) };
    case "analysis":
      return { ...f, analysis: f.analysis.filter((s) => s !== chip.value) };
    case "segment":
      return { ...f, segments: f.segments.filter((s) => s !== chip.value) };
    case "period":
      return { ...f, days: null };
    case "linked":
      return { ...f, linked: null };
    case "inPlane":
      return { ...f, inPlane: null };
    case "s1":
      return { ...f, s1: false };
  }
}

/** Whether the menu's filters or the search narrow the feed (the view and the work-item filter are apart). */
export function isNarrowed(f: FeedFilters): boolean {
  return Boolean(f.q.trim()) || chipsOf(f).length > 0;
}

/** One value toggled in a list filter (a checkbox of the menu). */
export function toggled<T>(values: readonly T[], value: T): T[] {
  return values.includes(value) ? values.filter((v) => v !== value) : [...values, value];
}

/** A yes/no filter's two checkboxes: checking one unchecks the other, checking it again clears the filter. */
export function toggledSide(current: Tristate, side: boolean): Tristate {
  return current === side ? null : side;
}

// ── The row (spec § 0 and § 4) ──────────────────────────────────────────────────────────────────────

const MARK_OF: Record<ReneState, MarkState> = {
  unread: "unread",
  to_decide: "to_decide",
  partial: "partial",
  analysed: "done",
  out: "out",
  claimed: "claimed",
};

/**
 * René's mark on a row, the panel's own rule (`feedbackState`, spec § 0.2): out, claimed, not read, to decide, partial,
 * analysed; `live` while he reads it now, as the panel shows it.
 */
export function rowMark(item: Pick<FeedItem, "reading" | "status" | "claimed_by">, live: boolean): MarkState {
  if (live) return "live";
  return MARK_OF[feedbackState({ analysed: item.reading.analysed, needs: [], status: item.status, claimedBy: item.claimed_by })];
}

// ── René's line: one chip per need (owner, 2026-12-12) ──────────────────────────────────────────────

/**
 * Where a need stands, as its chip says it: `placed` (its request's key), `to_decide` (open, waiting on the PO),
 * `later` (« plus tard »), `excluded` (« sans suite »), `answered` (open, but the documentation answers it: it waits on
 * no one, `domain.needs.is_open`).
 */
export type NeedChipState = "placed" | "to_decide" | "later" | "excluded" | "answered";

/** Resolutions the documentation answers (the panel's rule too, `feedback-panel.ts`). */
const ANSWERED: ReadonlySet<Resolution> = new Set(["exists", "shipped"]);

export function needChipState(need: Pick<FeedNeed, "state" | "resolution">): NeedChipState {
  if (need.state !== "open") return need.state;
  return need.resolution !== null && ANSWERED.has(need.resolution) ? "answered" : "to_decide";
}

/** The needs a feedback still has to settle (board 6, ADR-127: « 1 besoin à traiter »): those kept « plus tard ». */
export function toSettle(needs: readonly Pick<FeedNeed, "state" | "resolution">[]): number {
  return needs.filter((need) => needChipState(need) === "later").length;
}

/** At most this many need chips on René's line, then « +N »: the line stays one line. */
export const NEED_CHIPS_MAX = 3;

/** The chips René's line shows, the needs behind « +N », and the need count (said from 2 needs on; else null). */
export type NeedChips = { shown: FeedNeed[]; hidden: FeedNeed[]; count: number | null };

const NO_CHIPS: NeedChips = { shown: [], hidden: [], count: null };

/**
 * The needs as chips, in reading order (by position): none for a feedback René has not read, nor for a flagged one
 * (rule 11: its words were kept out, no quote either); `max` at most, the rest behind « +N ».
 */
export function needChips(item: Pick<FeedItem, "reading">, max = NEED_CHIPS_MAX): NeedChips {
  const r = item.reading;
  if (!r.analysed || r.suspicious_instruction || r.needs.length === 0) return NO_CHIPS;
  const needs = [...r.needs].sort((a, b) => a.position - b.position);
  return { shown: needs.slice(0, max), hidden: needs.slice(max), count: needs.length >= 2 ? needs.length : null };
}

/**
 * The requests the row still lists apart, on its right: those no need names (a flagged feedback's, a reading from
 * before analysis v2). A request a need names is in that need's chip: never shown twice.
 */
export function looseRequests(item: Pick<FeedItem, "reading" | "requests">): RequestLink[] {
  const named = new Set(item.reading.needs.flatMap((n) => (n.request ? [n.request.id] : [])));
  return item.requests.filter((r) => !named.has(r.id));
}

/** Whether René reads this row now: a guided step on it in the chat, or a run while it is still unread (the panel's). */
export function isReadingNow(item: Pick<FeedItem, "id" | "reading">, readingId: number | null, runRunning: boolean): boolean {
  return readingId === item.id || (runRunning && !item.reading.analysed);
}

/** How long ago, on the demo clock: minutes, hours today, « hier », then the date (the caller words each). */
export type Ago = { unit: "minutes"; n: number } | { unit: "hours"; n: number } | { unit: "yesterday" } | { unit: "date" };

/**
 * `at` against `now` (the page's `now`, `DEMO_NOW`): under an hour in minutes (1 at least), then hours while the
 * same calendar day, the day before « hier », else the date. Calendar days in the browser's zone.
 */
export function agoOf(at: Date, now: Date): Ago {
  const minutes = Math.floor((now.getTime() - at.getTime()) / 60_000);
  if (minutes < 60) return { unit: "minutes", n: Math.max(1, minutes) };
  const day = (d: Date) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  const days = Math.round((day(now) - day(at)) / 86_400_000);
  if (days <= 0) return { unit: "hours", n: Math.floor(minutes / 60) };
  return days === 1 ? { unit: "yesterday" } : { unit: "date" };
}

/** The feedback « Envoyer à l'analyse » sends: those still waiting on René or the PO (not analysed, not out). */
export function toAnalyse(items: readonly Pick<FeedItem, "id" | "status">[]): number[] {
  return items.filter((i) => i.status === "new" || i.status === "partial").map((i) => i.id);
}

/** The seen marks are written a page at a time at most (`PUT /feed/seen` takes 100 ids). */
export const SEEN_BATCH = 100;

export function batches<T>(values: readonly T[], size = SEEN_BATCH): T[][] {
  const out: T[][] = [];
  for (let i = 0; i < values.length; i += size) out.push(values.slice(i, i + size));
  return out;
}

// ── Keyboard and selection (spec § 5) ───────────────────────────────────────────────────────────────

/** The cursor after `j` (+1) or `k` (-1): the first row when there is none, and it stops at both ends. */
export function moveCursor(ids: readonly number[], current: number | null, step: 1 | -1): number | null {
  if (ids.length === 0) return null;
  const at = current === null ? -1 : ids.indexOf(current);
  if (at === -1) return ids[0];
  return ids[Math.min(ids.length - 1, Math.max(0, at + step))];
}

/** The checked set with one row toggled (`x`, a click on its box). */
export function toggleChecked(checked: ReadonlySet<number>, id: number): Set<number> {
  const next = new Set(checked);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  return next;
}

/** Shift+`j`/`k`: the row under the cursor and the next one checked, the cursor on the next one. */
export function extendSelection(
  ids: readonly number[],
  checked: ReadonlySet<number>,
  current: number | null,
  step: 1 | -1,
): { checked: Set<number>; cursor: number | null } {
  const cursor = moveCursor(ids, current, step);
  const next = new Set(checked);
  for (const id of [current, cursor]) if (id !== null) next.add(id);
  return { checked: next, cursor };
}

/** The selection bar's box: none, some or every loaded row checked. */
export function selectionState(ids: readonly number[], checked: ReadonlySet<number>): "none" | "some" | "all" {
  const n = ids.filter((id) => checked.has(id)).length;
  return n === 0 ? "none" : n === ids.length ? "all" : "some";
}

// ── The layout the PO picks (owner's picks: F1 by default, F2 at a click; comfortable by default) ───────────

export const INBOX_LAYOUTS = ["bar", "rail"] as const;
export type InboxLayout = (typeof INBOX_LAYOUTS)[number];
export const DENSITIES = ["comfortable", "compact"] as const;
export type Density = (typeof DENSITIES)[number];
export type InboxPrefs = { layout: InboxLayout; density: Density };

/** Stored per browser under a versioned key: a later shape gets a new key. */
export const INBOX_PREFS_KEY = "po-copilot.flux-inbox.v1";
export const DEFAULT_PREFS: InboxPrefs = { layout: "bar", density: "comfortable" };

/** What the key holds, read field by field: anything unknown falls back to the default. */
export function parseInboxPrefs(raw: string | null): InboxPrefs {
  if (!raw) return DEFAULT_PREFS;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return DEFAULT_PREFS;
    const { layout, density } = value as Record<string, unknown>;
    return {
      layout: INBOX_LAYOUTS.find((l) => l === layout) ?? DEFAULT_PREFS.layout,
      density: DENSITIES.find((d) => d === density) ?? DEFAULT_PREFS.density,
    };
  } catch {
    return DEFAULT_PREFS;
  }
}

// ── The open feedback's row, read live (owner's report 2026-12-14) ─────────────────────────────────────

/**
 * The feed's current row for a feedback, read from the feed query's pages (every filter's list the cache holds): the
 * panel's state line follows it, so a refetch after a step or a change updates it. Never a copy taken at the click:
 * a feedback whose row left the filtered list gives null, and the panel then derives its state from its own detail.
 */
export function rowOf(
  lists: readonly (readonly { items: readonly FeedItem[] }[] | undefined)[],
  id: number | null,
): FeedItem | null {
  if (id === null) return null;
  for (const pages of lists) {
    for (const page of pages ?? []) {
      const found = page.items.find((item) => item.id === id);
      if (found) return found;
    }
  }
  return null;
}
