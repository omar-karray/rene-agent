/*
 * Where René's window sits, as pure functions of what the PO chose and the viewport. Two states only: the launcher
 * pill (closed) and the window (open). Open, the window is either docked (a full-height panel on the left, below the
 * top bar, that pushes the page right) or floating (anywhere inside the viewport, moved by its header, resized from
 * its edges). Below 640 px it is a bottom sheet, never docked. The feedback sheet (right) never moves, shrinks or
 * hides the window: the window sits above the sheet, the sheet above the page. The pill is the PO's to place anywhere
 * on screen, kept left of the sheet while it is open; a floating window opens from the pill (`openFrom`) and goes back
 * into it, wherever the window was moved meanwhile.
 *
 * One side effect lives here, beside the geometry it reads: `publishLauncher`, the pill's footprint on the page, so
 * the sticky bars and panel feet (`.launcher-clear`, globals.css) keep clear of it.
 */

import {
  clamp,
  clampPos,
  clearance,
  launcherSafe,
  NO_LAUNCHER,
  clampSize as clampSizeWithin,
  cornerPos,
  expandedSize,
  finite,
  openFrom,
  parseObject,
  pillPos as pillPosIn,
  readPoint,
  readSize,
  resizeRect as resizeRectWithin,
  type Edges,
  type Point,
  type Rect,
  type Size,
  type Viewport,
} from "@/lib/float-window";

// The floating window's shared geometry (`lib/float-window.ts`, the activity window's too), bound to René's sizes.
export { clampPos, openFrom };
export type { Edges, Point, Rect, Size, Viewport };
export { EDGE, EXPANDED_HEIGHT_RATIO, EXPANDED_WIDTH, MARGIN, SHEET_WIDTH } from "@/lib/float-window";

export type ChatMode = "closed" | "open";
export type Placement = "floating" | "docked";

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
  /** Where the PO dragged the pill (its top-left; null: bottom left). The window does not move it. */
  pill: Point | null;
};

export const DEFAULT_SIZE: Size = { width: 420, height: 620 };
export const MIN_SIZE: Size = { width: 360, height: 420 };
export const DOCK_DEFAULT = 360; // docked opens at its narrowest: the page keeps the room (owner, 2026-12-09)
export const DOCK_MIN = 360;
export const DOCK_MAX_RATIO = 0.45;
export const NARROW_MAX = 640; // below, an open window is a full-width bottom sheet (the `sm` breakpoint)
export const PILL_FALLBACK: Size = { width: 200, height: 40 }; // the pill's size until it is measured

/** A first visit opens René docked on the left (the owner's call, 2026-12-09); from then on the PO's choice is kept. */
export const DEFAULT_PREFS: WindowPrefs = {
  mode: "open",
  placement: "docked",
  size: DEFAULT_SIZE,
  pos: null,
  expanded: false,
  largePos: null,
  dockWidth: DOCK_DEFAULT,
  pill: null,
};

export type Layout =
  | { kind: "launcher" }
  | ({ kind: "window" } & Rect)
  | { kind: "docked"; width: number; max: number; top: number }
  | { kind: "bottom-sheet" };

/** A size kept within René's minimum and the viewport (less an edge on each side). */
export function clampSize(size: Size, viewport: Viewport): Size {
  return clampSizeWithin(size, viewport, MIN_SIZE);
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
  return cornerPos(size, viewport, "bottom-left");
}

/** The floating window's size on this viewport, in its normal or its large size. */
function floatingSize(prefs: WindowPrefs, expanded: boolean, viewport: Viewport): Size {
  const wanted = expanded ? expandedSize(viewport) : prefs.size;
  return clampSize(wanted, viewport);
}

/** The floating window's rectangle on this viewport, in its normal or its large size. */
export function floatingRect(prefs: WindowPrefs, viewport: Viewport): Rect {
  const size = floatingSize(prefs, prefs.expanded, viewport);
  const pos = (prefs.expanded ? prefs.largePos : prefs.pos) ?? defaultPos(size, viewport);
  return { ...clampPos(pos, size, viewport), ...size };
}

/**
 * The pill's top-left on screen: where the PO put it (bottom left until then), wholly inside the viewport and, while
 * the feedback sheet is open, left of it when there is room (on a narrow screen the sheet takes the whole width).
 */
export function pillPos(pill: Point | null, size: Size, viewport: Viewport, sheetOpen: boolean): Point {
  return pillPosIn(pill, size, viewport, sheetOpen, "bottom-left");
}

/**
 * The prefs of a floating window opening from the pill: its size kept (normal and large), both positions recomputed
 * from where the pill is now. Moving the window afterwards changes them, never the pill.
 */
export function openedFrom(prefs: WindowPrefs, pill: Rect, viewport: Viewport): WindowPrefs {
  return {
    ...prefs,
    mode: "open",
    pos: openFrom(pill, floatingSize(prefs, false, viewport), viewport),
    largePos: openFrom(pill, floatingSize(prefs, true, viewport), viewport),
  };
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

/**
 * A window resized from some of its edges by (dx, dy): the opposite edges stay put, the size stays within René's
 * minimum, and the moved edges stay on screen.
 */
export function resizeRect(start: Rect, edges: Edges, dx: number, dy: number, viewport: Viewport): Rect {
  return resizeRectWithin(start, edges, dx, dy, viewport, MIN_SIZE);
}

// ── Stored prefs ────────────────────────────────────────────────────────────────────────────────────

/**
 * Stored prefs, read back defensively: anything malformed falls back to the defaults. `legacy` is the first
 * version's value (mode open | minimised | closed, size, expanded), read when no current one exists: its
 * « minimised » strip no longer exists and becomes the launcher pill.
 */
export function parsePrefs(raw: string | null, legacy: string | null = null): WindowPrefs {
  const value = parseObject(raw);
  if (value) {
    return {
      mode: value.mode === "open" ? "open" : "closed",
      placement: value.placement === "docked" ? "docked" : "floating",
      size: readSize(value.size) ?? DEFAULT_SIZE,
      pos: readPoint(value.pos),
      expanded: value.expanded === true,
      largePos: readPoint(value.largePos),
      dockWidth: finite(value.dockWidth) ? value.dockWidth : DOCK_DEFAULT,
      pill: readPoint(value.pill), // absent from a value stored before the pill could move: bottom left
    };
  }
  const old = parseObject(legacy);
  if (!old) return DEFAULT_PREFS;
  return {
    ...DEFAULT_PREFS,
    mode: old.mode === "open" ? "open" : "closed",
    size: readSize(old.size) ?? DEFAULT_SIZE,
    expanded: old.expanded === true,
  };
}

// ── The launcher's footprint ────────────────────────────────────────────────────────────────────────

/** What keeps clear of the pill: every sticky bottom bar and panel foot carries this class (globals.css). */
export const CLEAR_CLASS = "launcher-clear";

/**
 * Publishes where the pill sits (`pill`: its element; null: no pill, the window is open or docked): on the document,
 * `--launcher-safe-inline-start` / `-end` and `--launcher-safe-block` (`launcherSafe`, zero when the pill covers no
 * bottom bar); on each `.launcher-clear` element, `--clear-start` / `--clear-end`, the room it must leave for the
 * pill where they overlap (`clearance`), zero elsewhere. The class reads them: no page knows the pill.
 */
export function publishLauncher(pill: HTMLElement | null, viewport: Viewport): void {
  const rect = pill?.getBoundingClientRect() ?? null;
  const safe = rect ? launcherSafe(rect, viewport) : NO_LAUNCHER;
  const root = document.documentElement.style;
  root.setProperty("--launcher-safe-inline-start", `${safe.start}px`);
  root.setProperty("--launcher-safe-inline-end", `${safe.end}px`);
  root.setProperty("--launcher-safe-block", `${safe.block}px`);
  for (const el of document.querySelectorAll<HTMLElement>(`.${CLEAR_CLASS}`)) {
    const room = rect && safe !== NO_LAUNCHER ? clearance(el.getBoundingClientRect(), rect) : { start: 0, end: 0 };
    el.style.setProperty("--clear-start", `${room.start}px`);
    el.style.setProperty("--clear-end", `${room.end}px`);
  }
}

/**
 * Keeps the footprint current while the pill shows: now, then on each scroll (a panel foot scrolled under it),
 * resize and page change (a bar that mounts), one measure per frame; cleared when the pill goes.
 */
export function followLauncher(pill: HTMLElement, viewport: Viewport): () => void {
  let frame = 0;
  const measure = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => publishLauncher(pill, viewport));
  };
  publishLauncher(pill, viewport);
  window.addEventListener("scroll", measure, { capture: true, passive: true });
  window.addEventListener("resize", measure);
  const pages = new MutationObserver(measure); // children only: the styles written here are not changes it hears
  pages.observe(document.body, { childList: true, subtree: true });
  return () => {
    cancelAnimationFrame(frame);
    window.removeEventListener("scroll", measure, { capture: true });
    window.removeEventListener("resize", measure);
    pages.disconnect();
    publishLauncher(null, viewport);
  };
}
