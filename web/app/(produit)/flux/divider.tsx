"use client";

import { useRef, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import { useT } from "@/components/locale";
import { cn } from "@/lib/utils";
import { clampSplit, SPLIT_DEFAULT, SPLIT_MAX, SPLIT_MIN } from "./workspace";

/** Below these widths a pane stops being readable: the divider stops there (CSS min-widths back it up). */
const MIN_FEED_PX = 400;
const MIN_BACKLOG_PX = 340;
const STEP = 0.02;
const BIG_STEP = 0.1;

type Props = {
  /** The workspace: the split is a share of its width. */
  frame: RefObject<HTMLDivElement | null>;
  /** The pane the divider sizes (the feed), for aria-controls. */
  controls: string;
  split: number;
  /** While dragging: shown, not stored. */
  onPreview: (split: number | null) => void;
  /** Stored (drag end, keyboard, double-click). */
  onCommit: (split: number) => void;
  /** A folded pane leaves nothing to size: the divider is a plain hairline. */
  disabled: boolean;
};

/**
 * The hairline between the panes, draggable: a 1 px line with a wider invisible grip, a quiet handle on hover.
 * A `separator` for assistive tech, moved with the arrow keys (Shift for bigger steps), Home/End to the limits,
 * Enter or a double-click back to the default 7/5 split.
 */
export function Divider({ frame, controls, split, onPreview, onCommit, disabled }: Props) {
  const w = useT().flux.workspace;
  const drag = useRef<{ pointer: number; last: number } | null>(null);

  function bounds(): [number, number] {
    const width = frame.current?.getBoundingClientRect().width ?? 0;
    if (!width) return [SPLIT_MIN, SPLIT_MAX];
    const low = Math.max(SPLIT_MIN, MIN_FEED_PX / width);
    const high = Math.min(SPLIT_MAX, 1 - MIN_BACKLOG_PX / width);
    return low < high ? [low, high] : [SPLIT_DEFAULT, SPLIT_DEFAULT];
  }

  const fit = (value: number) => {
    const [low, high] = bounds();
    return Math.min(high, Math.max(low, value));
  };

  function splitAt(clientX: number): number {
    const rect = frame.current?.getBoundingClientRect();
    if (!rect || !rect.width) return split;
    return fit((clientX - rect.left) / rect.width);
  }

  function onPointerDown(event: PointerEvent<HTMLDivElement>) {
    if (disabled || event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { pointer: event.pointerId, last: split };
    // The whole page shows the resize cursor and selects no text while the divider moves.
    document.documentElement.classList.add("pane-resizing");
  }

  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    if (drag.current?.pointer !== event.pointerId) return;
    drag.current.last = splitAt(event.clientX);
    onPreview(drag.current.last);
  }

  function endDrag(event: PointerEvent<HTMLDivElement>) {
    if (drag.current?.pointer !== event.pointerId) return;
    const last = drag.current.last;
    drag.current = null;
    document.documentElement.classList.remove("pane-resizing");
    onCommit(last);
    onPreview(null);
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (disabled) return;
    const step = event.shiftKey ? BIG_STEP : STEP;
    const [low, high] = bounds();
    const next =
      event.key === "ArrowLeft"
        ? split - step
        : event.key === "ArrowRight"
          ? split + step
          : event.key === "Home"
            ? low
            : event.key === "End"
              ? high
              : event.key === "Enter"
                ? SPLIT_DEFAULT
                : null;
    if (next === null) return;
    event.preventDefault();
    onCommit(fit(clampSplit(next)));
  }

  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label={w.resize}
      aria-controls={controls}
      aria-valuemin={Math.round(SPLIT_MIN * 100)}
      aria-valuemax={Math.round(SPLIT_MAX * 100)}
      aria-valuenow={Math.round(split * 100)}
      aria-disabled={disabled || undefined}
      title={disabled ? undefined : w.resizeHint}
      tabIndex={disabled ? -1 : 0}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onLostPointerCapture={endDrag}
      onDoubleClick={() => !disabled && onCommit(fit(SPLIT_DEFAULT))}
      onKeyDown={onKeyDown}
      className={cn(
        "group relative z-[3] hidden w-px shrink-0 bg-border outline-none min-[1100px]:block",
        !disabled && "cursor-col-resize touch-none",
      )}
    >
      {!disabled && (
        <>
          {/* The grip: wider than the line, invisible. */}
          <span aria-hidden className="absolute inset-y-0 -left-1.5 -right-1.5" />
          {/* The line thickens a little after a short hover, at once while dragging or focused. */}
          <span
            aria-hidden
            className={cn(
              "pointer-events-none absolute inset-y-0 left-1/2 w-0.5 -translate-x-1/2 bg-transparent transition-colors delay-150 duration-150",
              "group-hover:bg-foreground/15 group-focus-visible:bg-ring group-focus-visible:delay-0 group-active:bg-foreground/30 group-active:delay-0",
            )}
          />
          <span
            aria-hidden
            className={cn(
              "pointer-events-none absolute top-1/2 left-1/2 h-8 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full border bg-background opacity-0 shadow-xs transition-opacity delay-150 duration-150",
              "group-hover:opacity-100 group-focus-visible:opacity-100 group-active:opacity-100",
            )}
          />
        </>
      )}
    </div>
  );
}
