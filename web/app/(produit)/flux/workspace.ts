"use client";

import { useCallback } from "react";
import { createLayoutStore } from "@/lib/layout-store";

/*
 * The Flux workspace's layout, one per browser: where the divider sits and which pane is folded to a rail, kept by
 * the shared layout store (`lib/layout-store.ts`, as the chat window's prefs): the server renders the default split,
 * the stored one takes over once hydrated. The key is versioned: a later shape gets a new key and old browsers fall
 * back to the default instead of misreading.
 */

export type PaneId = "feed" | "backlog";

export type WorkspaceLayout = {
  /** The feed's share of the width, between SPLIT_MIN and SPLIT_MAX. */
  split: number;
  /** At most one pane folded: folding the second unfolds the first. */
  collapsed: PaneId | null;
};

const STORAGE_KEY = "po-copilot.flux-layout.v1";
export const SPLIT_DEFAULT = 7 / 12;
export const SPLIT_MIN = 0.3;
export const SPLIT_MAX = 0.75;
/** The divider's limits, as the shared divider takes them. */
export const SPLIT = { min: SPLIT_MIN, max: SPLIT_MAX, initial: SPLIT_DEFAULT } as const;
const DEFAULT_LAYOUT: WorkspaceLayout = { split: SPLIT_DEFAULT, collapsed: null };

export const clampSplit = (split: number) => Math.min(SPLIT_MAX, Math.max(SPLIT_MIN, split));

function parseLayout(raw: string | null): WorkspaceLayout {
  if (!raw) return DEFAULT_LAYOUT;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null) return DEFAULT_LAYOUT;
    const { split, collapsed } = value as Record<string, unknown>;
    return {
      split: typeof split === "number" && Number.isFinite(split) ? clampSplit(split) : SPLIT_DEFAULT,
      collapsed: collapsed === "feed" || collapsed === "backlog" ? collapsed : null,
    };
  } catch {
    return DEFAULT_LAYOUT;
  }
}

const { read, write, useLayout } = createLayoutStore(STORAGE_KEY, parseLayout, DEFAULT_LAYOUT);

export function useWorkspaceLayout() {
  const layout = useLayout();
  const setSplit = useCallback((split: number) => write({ ...read(), split: clampSplit(split) }), []);
  /** Folds `pane`, or unfolds it when it already is; only one pane is ever folded. */
  const toggle = useCallback((pane: PaneId) => {
    const current = read();
    write({ ...current, collapsed: current.collapsed === pane ? null : pane });
  }, []);
  /** Unfolds `pane` if it is folded (a selection needs it in view). */
  const reveal = useCallback((pane: PaneId) => {
    if (read().collapsed === pane) write({ ...read(), collapsed: null });
  }, []);
  return { layout, setSplit, toggle, reveal };
}

/** The two-pane workspace (below it, one pane at a time under tabs). Keep in step with `min-[1100px]:` classes. */
export const WIDE_QUERY = "(min-width: 1100px)";
/** From here the Flux page fills the viewport and only its panes scroll (globals.css, « Flux workspace »). */
export const FRAMED_QUERY = "(min-width: 768px)";
