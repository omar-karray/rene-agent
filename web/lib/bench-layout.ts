/**
 * The question workbench's layout, as this browser keeps it (TC.17): pure functions only (type imports only), so
 * `lib/bench-layout.test.ts` runs them under Node, without a browser.
 *
 * The questions on the left, the chats on the right, the selected question's panel at the right edge. A vertical
 * divider sets the questions' share of the width, another the panel's; the questions fold to a rail. The chats (round
 * 9, owner 2026-12-11: up to four, A to D) are columns side by side in their letters' order, sharing their width
 * evenly; what cannot hold them all (`chatColumns`) keeps the focused chat a column and folds the others to rails, a
 * click on a rail bringing that chat to the front. The keys are versioned, as Flux's: a later shape gets a new key, and
 * an old browser falls back to the default (v3 held « both », « stack » and « chatFolded »: the chats as tabs).
 */
import type { Slot } from "./bench-workbench";

export type BenchPane = "questions";

export type BenchLayout = {
  /** The questions' share of the width. */
  split: number;
  /** The questions folded to a rail. */
  questionsFolded: boolean;
  /** The question's side panel's share of the width, when it is open (owner, 2026-12-11: it pushes the view). */
  panel: number;
};

/** A divider's shares: where it may go, and where Enter or a double-click puts it back. */
export type Limits = { readonly min: number; readonly max: number; readonly initial: number };

export const LAYOUT_KEY = "po-copilot.console.bench-layout.v4";
export const SPLIT: Limits = { min: 0.25, max: 0.75, initial: 0.55 };
export const PANEL: Limits = { min: 0.22, max: 0.5, initial: 0.32 };
/** The panel's divider sets what stays left of it: the panel's limits, read from the left. */
export const WORK: Limits = { min: 1 - PANEL.max, max: 1 - PANEL.min, initial: 1 - PANEL.initial };
export const DEFAULT_LAYOUT: BenchLayout = { split: SPLIT.initial, questionsFolded: false, panel: PANEL.initial };

export const clamp = (limits: Limits, value: number) => Math.min(limits.max, Math.max(limits.min, value));

const share = (limits: Limits, value: unknown) =>
  typeof value === "number" && Number.isFinite(value) ? clamp(limits, value) : limits.initial;

/** What the key holds, read: anything unreadable or out of range falls back, field by field, to the default. */
export function parseLayout(raw: string | null): BenchLayout {
  if (!raw) return DEFAULT_LAYOUT;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return DEFAULT_LAYOUT;
    const { split, questionsFolded, panel } = value as Record<string, unknown>;
    return { split: share(SPLIT, split), questionsFolded: questionsFolded === true, panel: share(PANEL, panel) };
  } catch {
    return DEFAULT_LAYOUT;
  }
}

/** Folds the questions, or unfolds them when they already are. */
export function toggleFold(layout: BenchLayout, pane: BenchPane): BenchLayout {
  return pane === "questions" ? { ...layout, questionsFolded: !layout.questionsFolded } : layout;
}

/** A chat column's narrowest (its header, its line, a readable thread), and a rail's width. */
export const CHAT_MIN_PX = 300;
export const CHAT_RAIL_PX = 44;

/** Which open chats show as columns, which as rails (both lists in the letters' order). */
export type ChatColumns = { wide: Slot[]; rails: Slot[] };

/**
 * The open chats laid out in `widthPx` (round 9): every one a column when the width holds them all at `CHAT_MIN_PX`;
 * else as many columns as it holds (at least one), the focused chat among them with its next neighbours (the window
 * kept inside the row), the others rails of `CHAT_RAIL_PX`. `addRail`: the « + Chat » rail takes its room too (a chat is
 * free).
 */
export function chatColumns(open: readonly Slot[], focus: Slot | null, widthPx: number, addRail: boolean): ChatColumns {
  const n = open.length;
  if (n === 0) return { wide: [], rails: [] };
  const room = widthPx - (addRail ? CHAT_RAIL_PX : 0);
  let k = n;
  while (k > 1 && k * CHAT_MIN_PX + (n - k) * CHAT_RAIL_PX > room) k -= 1;
  const at = Math.max(0, focus === null ? 0 : open.indexOf(focus));
  const start = Math.min(at, n - k);
  const wide = open.slice(start, start + k);
  return { wide, rails: open.filter((s) => !wide.includes(s)) };
}

/**
 * How much room the workbench has (round 9, owner 2026-12-11): three panes side by side from 1280 px (`xl`), two from
 * 1024 px (`lg`, the split workspace), else the panes stack (a phone, a narrow window).
 */
export type Room = "three" | "two" | "stacked";

export function roomOf(lg: boolean, xl: boolean): Room {
  return xl ? "three" : lg ? "two" : "stacked";
}

/** Where the question's panel shows: docked beside the chats (pushing them), or a sheet over the page. */
export type PanelPlace = "docked" | "sheet";

export type PanesShown = {
  /** The questions show as their rail. */
  questionsFolded: boolean;
  /** Folded only because the panel needs the room (two panes): the stored fold is unchanged. */
  questionsMadeRoom: boolean;
  /** Where the panel shows when a question is open. */
  panel: PanelPlace;
};

/**
 * What shows, given the room, the stored fold and whether the question's panel is open. With three panes' room, the
 * stored layout as it is. With two, the panel still docks beside the chats (never over them) and the questions give
 * way: their rail while the panel is open, the chat keeping the middle. Stacked, the panel is a sheet.
 */
export function panesShown(room: Room, questionsFolded: boolean, panelOpen: boolean): PanesShown {
  const madeRoom = room === "two" && panelOpen && !questionsFolded;
  return {
    questionsFolded: room !== "stacked" && (questionsFolded || madeRoom),
    questionsMadeRoom: madeRoom,
    panel: room === "stacked" ? "sheet" : "docked",
  };
}

/** The questions' rail clicked: with two panes' room and the panel open, the panel closes (the selection stays) so
 * the questions come back; the stored fold is then unfolded either way. */
export function unfoldQuestions(room: Room, panelOpen: boolean): { closePanel: boolean } {
  return { closePanel: room === "two" && panelOpen };
}
