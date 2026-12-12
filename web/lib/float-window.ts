/*
 * A floating window and its pill, as pure functions of what the person chose and the viewport: what René's window
 * (`app/(produit)/_components/chat/geometry.ts`) and the developer's activity window (`lib/activity-panel.ts`) share.
 * A window stays wholly on screen, within its minimum size; a pill sits in a bottom corner until it is dragged, kept
 * left of the open feedback sheet when there is room; a window opens from its pill and shrinks back into it.
 *
 * No React, no DOM, no path aliases: `float-window.test.ts` loads it with `node --test`.
 */

export type Size = { width: number; height: number };
export type Point = { x: number; y: number };
export type Rect = Point & Size;
export type Viewport = { width: number; height: number };
/** Which edges a resize handle moves. */
export type Edges = { n?: boolean; s?: boolean; e?: boolean; w?: boolean };
/** The bottom corner a pill or a window starts in. */
export type Corner = "bottom-left" | "bottom-right";

export const MARGIN = 16; // the default distance from the viewport's edges
export const EDGE = 8; // the closest a dragged window comes to an edge
export const EXPANDED_WIDTH = 720;
export const EXPANDED_HEIGHT_RATIO = 0.85;
export const SHEET_WIDTH = 576; // the feedback sheet's widest: `sm:max-w-xl`, 36rem (feedback-sheet.tsx)

export const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/** A size kept within `min` and the viewport (less an edge on each side). */
export function clampSize(size: Size, viewport: Viewport, min: Size): Size {
  const maxW = viewport.width - 2 * EDGE;
  const maxH = viewport.height - 2 * EDGE;
  return {
    width: clamp(size.width, Math.min(min.width, maxW), maxW),
    height: clamp(size.height, Math.min(min.height, maxH), maxH),
  };
}

/** A position that keeps a window of this size wholly on screen. */
export function clampPos(pos: Point, size: Size, viewport: Viewport): Point {
  return {
    x: clamp(pos.x, EDGE, Math.max(EDGE, viewport.width - size.width - EDGE)),
    y: clamp(pos.y, EDGE, Math.max(EDGE, viewport.height - size.height - EDGE)),
  };
}

/** The large size (« agrandir »): 720 wide, 85 % of the viewport's height, before it is clamped. */
export function expandedSize(viewport: Viewport): Size {
  return { width: EXPANDED_WIDTH, height: Math.round(viewport.height * EXPANDED_HEIGHT_RATIO) };
}

/** Where something of this size sits in a bottom corner, `MARGIN` from both edges. */
export function cornerPos(size: Size, viewport: Viewport, corner: Corner): Point {
  const y = viewport.height - size.height - MARGIN;
  return corner === "bottom-left" ? { x: MARGIN, y } : { x: viewport.width - size.width - MARGIN, y };
}

/**
 * A pill's top-left on screen: where it was put (its corner until then), wholly inside the viewport and, while the
 * feedback sheet is open, left of it when there is room (on a narrow screen the sheet takes the whole width).
 */
export function pillPos(wanted: Point | null, size: Size, viewport: Viewport, sheetOpen: boolean, corner: Corner): Point {
  const at = wanted ?? cornerPos(size, viewport, corner);
  const besideSheet = viewport.width - SHEET_WIDTH;
  const room = sheetOpen && besideSheet >= size.width + 2 * EDGE ? besideSheet : viewport.width;
  return clampPos(at, size, { width: room, height: viewport.height });
}

/**
 * Where a window of this size opens from the pill. On each axis, the pill's place between the two edges (0 at the
 * left or top, 1 at the right or bottom) picks the window's point that lands on the pill's same point: at the left
 * edge the left edges meet, at the right edge the right edges meet, in between it is proportional. So the window
 * grows from the pill toward the middle of the screen (pill bottom left → window's bottom left at the pill), then is
 * kept on screen.
 */
export function openFrom(pill: Rect, size: Size, viewport: Viewport): Point {
  const place = (start: number, length: number, room: number) =>
    clamp((start - EDGE) / Math.max(1, room - length - 2 * EDGE), 0, 1);
  const fx = place(pill.x, pill.width, viewport.width);
  const fy = place(pill.y, pill.height, viewport.height);
  const at = { x: pill.x + fx * (pill.width - size.width), y: pill.y + fy * (pill.height - size.height) };
  const pos = clampPos(at, size, viewport);
  return { x: Math.round(pos.x), y: Math.round(pos.y) };
}

/**
 * A window resized from some of its edges by (dx, dy): the opposite edges stay put, the size stays within `min`,
 * and the moved edges stay on screen.
 */
export function resizeRect(start: Rect, edges: Edges, dx: number, dy: number, viewport: Viewport, min: Size): Rect {
  const minW = Math.min(min.width, viewport.width - 2 * EDGE);
  const minH = Math.min(min.height, viewport.height - 2 * EDGE);
  let { x, y, width, height } = start;
  if (edges.e) width = clamp(start.width + dx, minW, viewport.width - EDGE - start.x);
  if (edges.w) {
    const right = start.x + start.width;
    x = clamp(start.x + dx, EDGE, right - minW);
    width = right - x;
  }
  if (edges.s) height = clamp(start.height + dy, minH, viewport.height - EDGE - start.y);
  if (edges.n) {
    const bottom = start.y + start.height;
    y = clamp(start.y + dy, EDGE, bottom - minH);
    height = bottom - y;
  }
  return { x, y, width, height };
}

export const KEY_STEP = 24; // px per arrow key on a move or resize handle; ×4 with Shift

/** An arrow key as a (dx, dy) step, or null for any other key. */
export function arrowStep(key: { key: string; shiftKey: boolean }): [number, number] | null {
  const step = key.shiftKey ? KEY_STEP * 4 : KEY_STEP;
  const delta: Record<string, [number, number]> = {
    ArrowRight: [step, 0],
    ArrowLeft: [-step, 0],
    ArrowDown: [0, step],
    ArrowUp: [0, -step],
  };
  return delta[key.key] ?? null;
}

// ── Stored values, read back defensively ──────────────────────────────────────────────────────────────

export const finite = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);

export function readSize(value: unknown): Size | null {
  const v = value as Partial<Size> | null | undefined;
  return v && finite(v.width) && finite(v.height) ? { width: v.width, height: v.height } : null;
}

export function readPoint(value: unknown): Point | null {
  const v = value as Partial<Point> | null | undefined;
  return v && finite(v.x) && finite(v.y) ? { x: v.x, y: v.y } : null;
}

/** A stored JSON object, or null for nothing, garbage or a non-object. */
export function parseObject(raw: string | null): Record<string, unknown> | null {
  if (!raw) return null;
  try {
    const value: unknown = JSON.parse(raw);
    return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}
