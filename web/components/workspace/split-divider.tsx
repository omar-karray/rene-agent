"use client";

import { useRef, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import { cn } from "@/lib/utils";

/*
 * The hairline between two panes of a workspace, draggable (Flux's feed and backlog, the console's question workbench).
 * Vertical, it sits between a left and a right pane and sets the left one's share of the width; horizontal, between a
 * top and a bottom pane and sets the top one's share of the height. Its words come from the screen that uses it: the
 * product's dictionaries in Flux, English in the console.
 */

const STEP = 0.02;
const BIG_STEP = 0.1;

/** The shares the divider moves between, and the one Enter or a double-click puts back. */
export type SplitLimits = { min: number; max: number; initial: number };

type Props = {
  orientation: "vertical" | "horizontal";
  /** The workspace: the split is a share of its width (vertical) or of its height (horizontal). */
  frame: RefObject<HTMLElement | null>;
  /** The pane the divider sizes (the first: left or top), for aria-controls. */
  controls: string;
  split: number;
  limits: SplitLimits;
  /** Below these sizes, in px, the first and the second pane stop being readable: the divider stops there (CSS min
   * sizes back it up). */
  minFirstPx: number;
  minSecondPx: number;
  /** While dragging: shown, not stored. */
  onPreview: (split: number | null) => void;
  /** Stored (drag end, keyboard, double-click). */
  onCommit: (split: number) => void;
  /** A folded pane leaves nothing to size: the divider is a plain hairline. */
  disabled: boolean;
  label: string;
  hint: string;
  className?: string;
};

/**
 * A 1 px line with a wider invisible grip, a quiet handle on hover. A `separator` for assistive tech, moved with the
 * arrow keys (Shift for bigger steps), Home/End to the limits, Enter or a double-click back to the initial split.
 */
export function SplitDivider({
  orientation,
  frame,
  controls,
  split,
  limits,
  minFirstPx,
  minSecondPx,
  onPreview,
  onCommit,
  disabled,
  label,
  hint,
  className,
}: Props) {
  const vertical = orientation === "vertical";
  const drag = useRef<{ pointer: number; last: number } | null>(null);
  const clamp = (value: number) => Math.min(limits.max, Math.max(limits.min, value));

  function length(rect: DOMRect): number {
    return vertical ? rect.width : rect.height;
  }

  function bounds(): [number, number] {
    const rect = frame.current?.getBoundingClientRect();
    const size = rect ? length(rect) : 0;
    if (!size) return [limits.min, limits.max];
    const low = Math.max(limits.min, minFirstPx / size);
    const high = Math.min(limits.max, 1 - minSecondPx / size);
    return low < high ? [low, high] : [limits.initial, limits.initial];
  }

  const fit = (value: number) => {
    const [low, high] = bounds();
    return Math.min(high, Math.max(low, value));
  };

  function splitAt(event: PointerEvent<HTMLDivElement>): number {
    const rect = frame.current?.getBoundingClientRect();
    if (!rect || !length(rect)) return split;
    return fit(vertical ? (event.clientX - rect.left) / rect.width : (event.clientY - rect.top) / rect.height);
  }

  // The whole page shows the resize cursor and selects no text while the divider moves (globals.css).
  const resizing = vertical ? "pane-resizing" : "pane-resizing-rows";

  function onPointerDown(event: PointerEvent<HTMLDivElement>) {
    if (disabled || event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { pointer: event.pointerId, last: split };
    document.documentElement.classList.add(resizing);
  }

  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    if (drag.current?.pointer !== event.pointerId) return;
    drag.current.last = splitAt(event);
    onPreview(drag.current.last);
  }

  function endDrag(event: PointerEvent<HTMLDivElement>) {
    if (drag.current?.pointer !== event.pointerId) return;
    const last = drag.current.last;
    drag.current = null;
    document.documentElement.classList.remove(resizing);
    onCommit(last);
    onPreview(null);
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (disabled) return;
    const step = event.shiftKey ? BIG_STEP : STEP;
    const [low, high] = bounds();
    const back = vertical ? "ArrowLeft" : "ArrowUp";
    const forward = vertical ? "ArrowRight" : "ArrowDown";
    const next =
      event.key === back
        ? split - step
        : event.key === forward
          ? split + step
          : event.key === "Home"
            ? low
            : event.key === "End"
              ? high
              : event.key === "Enter"
                ? limits.initial
                : null;
    if (next === null) return;
    event.preventDefault();
    onCommit(fit(clamp(next)));
  }

  return (
    <div
      role="separator"
      aria-orientation={orientation}
      aria-label={label}
      aria-controls={controls}
      aria-valuemin={Math.round(limits.min * 100)}
      aria-valuemax={Math.round(limits.max * 100)}
      aria-valuenow={Math.round(split * 100)}
      aria-disabled={disabled || undefined}
      title={disabled ? undefined : hint}
      tabIndex={disabled ? -1 : 0}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onLostPointerCapture={endDrag}
      onDoubleClick={() => !disabled && onCommit(fit(limits.initial))}
      onKeyDown={onKeyDown}
      className={cn(
        "group relative z-[3] shrink-0 bg-border outline-none",
        vertical ? "w-px" : "h-px",
        !disabled && (vertical ? "cursor-col-resize touch-none" : "cursor-row-resize touch-none"),
        className,
      )}
    >
      {!disabled && (
        <>
          {/* The grip: wider than the line, invisible. */}
          <span aria-hidden className={cn("absolute", vertical ? "inset-y-0 -left-1.5 -right-1.5" : "inset-x-0 -top-1.5 -bottom-1.5")} />
          {/* The line thickens a little after a short hover, at once while dragging or focused. */}
          <span
            aria-hidden
            className={cn(
              "pointer-events-none absolute bg-transparent transition-colors delay-150 duration-150",
              vertical ? "inset-y-0 left-1/2 w-0.5 -translate-x-1/2" : "inset-x-0 top-1/2 h-0.5 -translate-y-1/2",
              "group-hover:bg-foreground/15 group-focus-visible:bg-ring group-focus-visible:delay-0 group-active:bg-foreground/30 group-active:delay-0",
            )}
          />
          <span
            aria-hidden
            className={cn(
              "pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border bg-background opacity-0 shadow-xs transition-opacity delay-150 duration-150",
              vertical ? "h-8 w-1.5" : "h-1.5 w-8",
              "group-hover:opacity-100 group-focus-visible:opacity-100 group-active:opacity-100",
            )}
          />
        </>
      )}
    </div>
  );
}
