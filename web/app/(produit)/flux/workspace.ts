"use client";

import { useCallback, useSyncExternalStore } from "react";

/*
 * The Flux workspace's layout, one per browser: where the divider sits and which pane is folded to a rail.
 * A tiny external store over localStorage (the chat window's prefs follow the same pattern): the server renders the
 * default split, the stored one takes over once hydrated. The key is versioned: a later shape gets a new key and
 * old browsers fall back to the default instead of misreading.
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

let cache: WorkspaceLayout | null = null;
const listeners = new Set<() => void>();

function read(): WorkspaceLayout {
  if (cache === null) {
    try {
      cache = parseLayout(window.localStorage.getItem(STORAGE_KEY));
    } catch {
      cache = DEFAULT_LAYOUT;
    }
  }
  return cache;
}

function write(next: WorkspaceLayout): void {
  cache = next;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // storage disabled: the layout lasts for the page
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useWorkspaceLayout() {
  const layout = useSyncExternalStore(subscribe, read, () => DEFAULT_LAYOUT);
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

/** A media query as a boolean; `fallback` is the server's (and first hydration's) answer. */
export function useMediaQuery(query: string, fallback: boolean): boolean {
  return useSyncExternalStore(
    useCallback(
      (listener: () => void) => {
        const list = window.matchMedia(query);
        list.addEventListener("change", listener);
        return () => list.removeEventListener("change", listener);
      },
      [query],
    ),
    () => window.matchMedia(query).matches,
    () => fallback,
  );
}

/** The two-pane workspace (below it, one pane at a time under tabs). Keep in step with `min-[1100px]:` classes. */
export const WIDE_QUERY = "(min-width: 1100px)";
/** From here the Flux page fills the viewport and only its panes scroll (globals.css, « Flux workspace »). */
export const FRAMED_QUERY = "(min-width: 768px)";
