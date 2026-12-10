/**
 * The question workbench's layout, as this browser keeps it (TC.17): pure functions only (no React, no runtime
 * import), so `lib/bench-layout.test.ts` runs them under Node, without a browser.
 *
 * Three panes: the questions on the left, chat A at the top right, chat B at the bottom right (each showing one
 * session). A vertical divider sets the questions' share of the width, a horizontal one A's share of the chats'
 * height. The questions fold to a rail (the chats take the width); one chat at a time folds to a strip (the other takes
 * its height); chat B may be hidden (A takes the height). The keys are versioned, as Flux's: a later shape gets a new
 * key, and an old browser falls back to the default.
 */

export type BenchPane = "questions" | "a" | "b";

export type BenchLayout = {
  /** The questions' share of the width. */
  split: number;
  /** Chat A's share of the chats' height. */
  stack: number;
  /** The questions folded to a rail. */
  questionsFolded: boolean;
  /** At most one chat folded: folding the other unfolds it. */
  chatFolded: "a" | "b" | null;
  /** Chat B shown under A; hidden, A takes the height. */
  paneB: boolean;
};

/** A divider's shares: where it may go, and where Enter or a double-click puts it back. */
export type Limits = { readonly min: number; readonly max: number; readonly initial: number };

export const LAYOUT_KEY = "po-copilot.console.bench-layout.v2";
export const SPLIT: Limits = { min: 0.25, max: 0.75, initial: 0.55 };
export const STACK: Limits = { min: 0.15, max: 0.85, initial: 0.5 };
export const DEFAULT_LAYOUT: BenchLayout = {
  split: SPLIT.initial,
  stack: STACK.initial,
  questionsFolded: false,
  chatFolded: null,
  paneB: true,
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
    const { split, stack, questionsFolded, chatFolded, paneB } = value as Record<string, unknown>;
    return {
      split: share(SPLIT, split),
      stack: share(STACK, stack),
      questionsFolded: questionsFolded === true,
      chatFolded: chatFolded === "a" || chatFolded === "b" ? chatFolded : null,
      paneB: paneB !== false,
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

/** Shows or hides chat B; hidden, nothing stays folded (A alone holds the height). */
export function togglePaneB(layout: BenchLayout): BenchLayout {
  return { ...layout, paneB: !layout.paneB, chatFolded: null };
}
