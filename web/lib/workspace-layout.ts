/**
 * A two-pane workspace's layout, as a browser keeps it (Flux's feed and backlog): where the divider sits and which
 * pane is folded to a rail. Pure functions only (no React, no runtime import), so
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

/**
 * Where a divider may go in a frame `size` px long: the limits, narrowed so neither pane falls under its minimum (in
 * px). A frame too small for both minimums pins the divider at its initial share.
 */
export function splitBounds(limits: SplitLimits, size: number, minFirstPx: number, minSecondPx: number): readonly [number, number] {
  if (!size) return [limits.min, limits.max];
  const low = Math.max(limits.min, minFirstPx / size);
  const high = Math.min(limits.max, 1 - minSecondPx / size);
  return low < high ? [low, high] : [limits.initial, limits.initial];
}

/** One step of a drag: the pointer at `position` px along a frame that starts at `start` and is `size` px long, as a share within `bounds`. */
export function splitAt(position: number, start: number, size: number, bounds: readonly [number, number]): number {
  if (!size) return bounds[0];
  return Math.min(bounds[1], Math.max(bounds[0], (position - start) / size));
}

/**
 * Coalesces calls to one per animation frame, the last value winning: a drag's pointer moves come faster than the
 * screen paints, and only the last one of a frame needs drawing. `flush` draws a pending value now (the drag's end);
 * `cancel` drops it.
 */
export function perFrame<T>(
  draw: (value: T) => void,
  request: (callback: () => void) => number,
  cancelFrame: (handle: number) => void,
): { push: (value: T) => void; flush: () => void; cancel: () => void } {
  let handle: number | null = null;
  let pending: { value: T } | null = null;
  const run = () => {
    handle = null;
    if (pending === null) return;
    const { value } = pending;
    pending = null;
    draw(value);
  };
  return {
    push(value) {
      pending = { value };
      if (handle === null) handle = request(run);
    },
    flush() {
      if (handle !== null) cancelFrame(handle);
      run();
    },
    cancel() {
      if (handle !== null) cancelFrame(handle);
      handle = null;
      pending = null;
    },
  };
}
