/**
 * The question workbench's layout, as this browser keeps it (TC.17): pure functions only (no React, no runtime
 * import), so `lib/bench-layout.test.ts` runs them under Node, without a browser.
 *
 * The questions on the left, the chat on the right: one chat at a time (A or B, picked above it), or both, A above
 * B (owner, 2026-12-11: one chat by default). A vertical divider sets the questions' share of the width; with both
 * chats, a horizontal one sets A's share of their height. The questions fold to a rail (the chat takes the width); with
 * both chats, one at a time folds to a strip (the other takes its height). The keys are versioned, as Flux's: a later
 * shape gets a new key, and an old browser falls back to the default (v2 held « paneB », shown by default).
 */

export type BenchPane = "questions" | "a" | "b";

export type BenchLayout = {
  /** The questions' share of the width. */
  split: number;
  /** Chat A's share of the chats' height. */
  stack: number;
  /** The questions folded to a rail. */
  questionsFolded: boolean;
  /** At most one chat folded (both shown): folding the other unfolds it. */
  chatFolded: "a" | "b" | null;
  /** Both chats shown, A above B; off, one chat at a time. */
  both: boolean;
  /** The question's side panel's share of the width, when it is open (owner, 2026-12-11: it pushes the view). */
  panel: number;
};

/** A divider's shares: where it may go, and where Enter or a double-click puts it back. */
export type Limits = { readonly min: number; readonly max: number; readonly initial: number };

export const LAYOUT_KEY = "po-copilot.console.bench-layout.v3";
export const SPLIT: Limits = { min: 0.25, max: 0.75, initial: 0.55 };
export const STACK: Limits = { min: 0.15, max: 0.85, initial: 0.5 };
export const PANEL: Limits = { min: 0.22, max: 0.5, initial: 0.32 };
/** The panel's divider sets what stays left of it: the panel's limits, read from the left. */
export const WORK: Limits = { min: 1 - PANEL.max, max: 1 - PANEL.min, initial: 1 - PANEL.initial };
export const DEFAULT_LAYOUT: BenchLayout = {
  split: SPLIT.initial,
  stack: STACK.initial,
  questionsFolded: false,
  chatFolded: null,
  both: false,
  panel: PANEL.initial,
};

export const clamp = (limits: Limits, value: number) => Math.min(limits.max, Math.max(limits.min, value));

const share = (limits: Limits, value: unknown) =>
  typeof value === "number" && Number.isFinite(value) ? clamp(limits, value) : limits.initial;

/** What the key holds, read: anything unreadable or out of range falls back, field by field, to the default. */
export function parseLayout(raw: string | null): BenchLayout {
  if (!raw) return DEFAULT_LAYOUT;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return DEFAULT_LAYOUT;
    const { split, stack, questionsFolded, chatFolded, both, panel } = value as Record<string, unknown>;
    return {
      split: share(SPLIT, split),
      stack: share(STACK, stack),
      questionsFolded: questionsFolded === true,
      chatFolded: chatFolded === "a" || chatFolded === "b" ? chatFolded : null,
      both: both === true,
      panel: share(PANEL, panel),
    };
  } catch {
    return DEFAULT_LAYOUT;
  }
}

/** Folds `pane`, or unfolds it when it already is. Folding a chat unfolds the other: one of them stays in view. */
export function toggleFold(layout: BenchLayout, pane: BenchPane): BenchLayout {
  if (pane === "questions") return { ...layout, questionsFolded: !layout.questionsFolded };
  return { ...layout, chatFolded: layout.chatFolded === pane ? null : pane };
}

/** Shows both chats, or one at a time; either way nothing stays folded (one chat holds the height). */
export function toggleBoth(layout: BenchLayout): BenchLayout {
  return { ...layout, both: !layout.both, chatFolded: null };
}
