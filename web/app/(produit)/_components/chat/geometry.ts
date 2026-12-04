/*
 * Where René's window sits, as pure functions of what the PO chose and the viewport. Two states only: the launcher
 * pill (closed) and the window (open). Open, the window is either docked (a full-height panel on the left, below the
 * top bar, that pushes the page right) or floating (anywhere inside the viewport, moved by its header, resized from
 * its edges). Below 640 px it is a bottom sheet, never docked. The feedback sheet (right) never moves, shrinks or
 * hides it: the window sits above the sheet, the sheet above the page.
 */

export type ChatMode = "closed" | "open";
export type Placement = "floating" | "docked";
export type Size = { width: number; height: number };
export type Point = { x: number; y: number };
export type Rect = Point & Size;
export type Viewport = { width: number; height: number };

export type WindowPrefs = {
  mode: ChatMode;
  placement: Placement;
  /** The floating window in its normal size, and where the PO put it (null: bottom left). */
  size: Size;
  pos: Point | null;
  /** « Agrandir », with its own position, so going back to the normal size returns to where it was. */
  expanded: boolean;
  largePos: Point | null;
  dockWidth: number;
};

export const MARGIN = 16; // the default distance from the viewport's edges
export const EDGE = 8; // the closest a dragged window comes to an edge
export const DEFAULT_SIZE: Size = { width: 420, height: 620 };
export const MIN_SIZE: Size = { width: 360, height: 420 };
export const EXPANDED_WIDTH = 720;
export const EXPANDED_HEIGHT_RATIO = 0.85;
export const DOCK_DEFAULT = 400;
export const DOCK_MIN = 360;
export const DOCK_MAX_RATIO = 0.45;
export const NARROW_MAX = 640; // below, an open window is a full-width bottom sheet (the `sm` breakpoint)

export const DEFAULT_PREFS: WindowPrefs = {
  mode: "closed",
  placement: "floating",
  size: DEFAULT_SIZE,
  pos: null,
  expanded: false,
  largePos: null,
  dockWidth: DOCK_DEFAULT,
};

export type Layout =
  | { kind: "launcher" }
  | ({ kind: "window" } & Rect)
  | { kind: "docked"; width: number; max: number; top: number }
  | { kind: "bottom-sheet" };

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/** A size kept within the minimum and the viewport (less an edge on each side). */
export function clampSize(size: Size, viewport: Viewport): Size {
  const maxW = viewport.width - 2 * EDGE;
  const maxH = viewport.height - 2 * EDGE;
  return {
    width: clamp(size.width, Math.min(MIN_SIZE.width, maxW), maxW),
    height: clamp(size.height, Math.min(MIN_SIZE.height, maxH), maxH),
  };
}

/** A position that keeps a window of this size wholly on screen. */
export function clampPos(pos: Point, size: Size, viewport: Viewport): Point {
  return {
    x: clamp(pos.x, EDGE, Math.max(EDGE, viewport.width - size.width - EDGE)),
    y: clamp(pos.y, EDGE, Math.max(EDGE, viewport.height - size.height - EDGE)),
  };
}

/** The docked panel's widest: 45 % of the viewport, never under the minimum. */
export function dockMax(viewportWidth: number): number {
  return Math.max(DOCK_MIN, Math.round(viewportWidth * DOCK_MAX_RATIO));
}

/** The docked panel's width: at least 360, at most 45 % of the viewport. */
export function clampDock(width: number, viewportWidth: number): number {
  return clamp(width, DOCK_MIN, dockMax(viewportWidth));
}

/** Bottom left, the launcher's corner: where a window opens until the PO moves it. */
function defaultPos(size: Size, viewport: Viewport): Point {
  return { x: MARGIN, y: viewport.height - size.height - MARGIN };
}

/** The floating window's rectangle on this viewport, in its normal or its large size. */
export function floatingRect(prefs: WindowPrefs, viewport: Viewport): Rect {
  const wanted = prefs.expanded
    ? { width: EXPANDED_WIDTH, height: Math.round(viewport.height * EXPANDED_HEIGHT_RATIO) }
    : prefs.size;
  const size = clampSize(wanted, viewport);
  const pos = (prefs.expanded ? prefs.largePos : prefs.pos) ?? defaultPos(size, viewport);
  return { ...clampPos(pos, size, viewport), ...size };
}

/** `top`: the top bar's height, which the docked panel starts below. */
export function layout(prefs: WindowPrefs, viewport: Viewport, top: number): Layout {
  if (prefs.mode === "closed") return { kind: "launcher" };
  if (viewport.width < NARROW_MAX) return { kind: "bottom-sheet" };
  if (prefs.placement === "docked") {
    return { kind: "docked", width: clampDock(prefs.dockWidth, viewport.width), max: dockMax(viewport.width), top };
  }
  return { kind: "window", ...floatingRect(prefs, viewport) };
}

/** Which edges a resize handle moves. */
export type Edges = { n?: boolean; s?: boolean; e?: boolean; w?: boolean };

/**
 * A window resized from some of its edges by (dx, dy): the opposite edges stay put, the size stays within the
 * minimum, and the moved edges stay on screen.
 */
export function resizeRect(start: Rect, edges: Edges, dx: number, dy: number, viewport: Viewport): Rect {
  const minW = Math.min(MIN_SIZE.width, viewport.width - 2 * EDGE);
  const minH = Math.min(MIN_SIZE.height, viewport.height - 2 * EDGE);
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

// ── Stored prefs ────────────────────────────────────────────────────────────────────────────────────

const finite = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);

function readSize(value: unknown): Size | null {
  const v = value as Partial<Size> | null | undefined;
  return v && finite(v.width) && finite(v.height) ? { width: v.width, height: v.height } : null;
}

function readPoint(value: unknown): Point | null {
  const v = value as Partial<Point> | null | undefined;
  return v && finite(v.x) && finite(v.y) ? { x: v.x, y: v.y } : null;
}

function parse(raw: string | null): Record<string, unknown> | null {
  if (!raw) return null;
  try {
    const value: unknown = JSON.parse(raw);
    return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

/**
 * Stored prefs, read back defensively: anything malformed falls back to the defaults. `legacy` is the first
 * version's value (mode open | minimised | closed, size, expanded), read when no current one exists: its
 * « minimised » strip no longer exists and becomes the launcher pill.
 */
export function parsePrefs(raw: string | null, legacy: string | null = null): WindowPrefs {
  const value = parse(raw);
  if (value) {
    return {
      mode: value.mode === "open" ? "open" : "closed",
      placement: value.placement === "docked" ? "docked" : "floating",
      size: readSize(value.size) ?? DEFAULT_SIZE,
      pos: readPoint(value.pos),
      expanded: value.expanded === true,
      largePos: readPoint(value.largePos),
      dockWidth: finite(value.dockWidth) ? value.dockWidth : DOCK_DEFAULT,
    };
  }
  const old = parse(legacy);
  if (!old) return DEFAULT_PREFS;
  return {
    ...DEFAULT_PREFS,
    mode: old.mode === "open" ? "open" : "closed",
    size: readSize(old.size) ?? DEFAULT_SIZE,
    expanded: old.expanded === true,
  };
}
