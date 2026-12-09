/**
 * The question workbench's layout and its conversation switch, as this browser keeps them (TC.17): pure functions
 * only (no React, no runtime import), so `api/tests/test_bench_layout.py` runs them under Node, without a browser.
 *
 * Three panes: the questions on the left, René A at the top right, René B at the bottom right. A vertical divider
 * sets the questions' share of the width, a horizontal one René A's share of the chats' height. The questions fold to
 * a rail (the chats take the width); one chat at a time folds to a strip (the other takes its height). The keys are
 * versioned, as Flux's: a later shape gets a new key, and an old browser falls back to the default.
 */

export type BenchPane = "questions" | "a" | "b";

export type BenchLayout = {
  /** The questions' share of the width. */
  split: number;
  /** René A's share of the chats' height. */
  stack: number;
  /** The questions folded to a rail. */
  questionsFolded: boolean;
  /** At most one chat folded: folding the other unfolds it. */
  chatFolded: "a" | "b" | null;
};

/** A divider's shares: where it may go, and where Enter or a double-click puts it back. */
export type Limits = { readonly min: number; readonly max: number; readonly initial: number };

export const LAYOUT_KEY = "po-copilot.console.bench-layout.v1";
export const SPLIT: Limits = { min: 0.25, max: 0.75, initial: 0.55 };
export const STACK: Limits = { min: 0.15, max: 0.85, initial: 0.5 };
export const DEFAULT_LAYOUT: BenchLayout = {
  split: SPLIT.initial,
  stack: STACK.initial,
  questionsFolded: false,
  chatFolded: null,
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
    const { split, stack, questionsFolded, chatFolded } = value as Record<string, unknown>;
    return {
      split: share(SPLIT, split),
      stack: share(STACK, stack),
      questionsFolded: questionsFolded === true,
      chatFolded: chatFolded === "a" || chatFolded === "b" ? chatFolded : null,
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

/** How the questions are asked: each alone in a fresh thread, or in order in one conversation per chat. */
export type AskMode = "alone" | "conversation";

export const MODE_KEY = "po-copilot.console.bench-mode.v1";

export function parseMode(raw: string | null): AskMode {
  try {
    return raw !== null && JSON.parse(raw) === "conversation" ? "conversation" : "alone";
  } catch {
    return "alone";
  }
}
