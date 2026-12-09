/**
 * A two-pane workspace's layout, as a browser keeps it (Flux's feed and backlog, Priorisation's plan and bugs): where
 * the divider sits and which pane is folded to a rail. Pure functions only (no React, no runtime import), so
 * `node --test` runs them as they are (workspace-layout.test.ts); `components/workspace/two-panes.tsx` stores the
 * layout and draws the workspace.
 */

/** The shares the divider moves between, and the one Enter or a double-click puts back. */
export type SplitLimits = { readonly min: number; readonly max: number; readonly initial: number };

/** The two panes, first (left) then second (right). */
export type PanePair<P extends string> = readonly [P, P];

export type TwoPaneLayout<P extends string> = {
  /** The first pane's share of the width, between the limits. */
  split: number;
  /** At most one pane folded: folding the second unfolds the first. */
  collapsed: P | null;
};

export const clampShare = (limits: SplitLimits, value: number) => Math.min(limits.max, Math.max(limits.min, value));

export function defaultLayout<P extends string>(limits: SplitLimits): TwoPaneLayout<P> {
  return { split: limits.initial, collapsed: null };
}

/**
 * What the key holds, read: anything unreadable or out of range falls back, field by field, to the default; a folded
 * pane this workspace does not have reads as none folded.
 */
export function parseLayout<P extends string>(raw: string | null, panes: PanePair<P>, limits: SplitLimits): TwoPaneLayout<P> {
  const fallback = defaultLayout<P>(limits);
  if (!raw) return fallback;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return fallback;
    const { split, collapsed } = value as Record<string, unknown>;
    return {
      split: typeof split === "number" && Number.isFinite(split) ? clampShare(limits, split) : limits.initial,
      collapsed: panes.find((pane) => pane === collapsed) ?? null,
    };
  } catch {
    return fallback;
  }
}

/** Folds `pane`, or unfolds it when it already is; only one pane is ever folded. */
export function toggleFold<P extends string>(layout: TwoPaneLayout<P>, pane: P): TwoPaneLayout<P> {
  return { ...layout, collapsed: layout.collapsed === pane ? null : pane };
}

/** Unfolds `pane` if it is folded (a selection needs it in view); the same layout otherwise. */
export function revealPane<P extends string>(layout: TwoPaneLayout<P>, pane: P): TwoPaneLayout<P> {
  return layout.collapsed === pane ? { ...layout, collapsed: null } : layout;
}
