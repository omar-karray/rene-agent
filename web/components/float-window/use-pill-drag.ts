"use client";

import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { arrowStep, type Point } from "@/lib/float-window";
import { track } from "./pointer";

const DRAG_THRESHOLD = 4; // px a pointer travels before a press on the pill becomes a drag (a click opens it)

/**
 * A pill the person drags anywhere on screen (by the pill itself, or with the arrow keys once focused), and that opens
 * its window on a click: a press that moves less than `DRAG_THRESHOLD` is a click. `moveTo` places the pill's top-left
 * (`transient` while the pointer is down: the screen follows, nothing is stored); `commit` stores where a drag ended.
 * René's launcher and the activity window's strip.
 */
export function usePillDrag({
  moveTo,
  commit,
  onOpen,
}: {
  moveTo: (to: Point, transient: boolean) => void;
  commit: () => void;
  onOpen: () => void;
}) {
  const dragged = useRef(false);
  const [dragging, setDragging] = useState(false);

  function onPointerDown(e: PointerEvent<HTMLButtonElement>) {
    if (e.button !== 0) return;
    const from = e.currentTarget.getBoundingClientRect();
    dragged.current = false;
    track(
      e,
      (dx, dy) => {
        if (!dragged.current && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
        dragged.current = true;
        setDragging(true);
        moveTo({ x: from.x + dx, y: from.y + dy }, true);
      },
      () => {
        if (dragged.current) commit();
        setDragging(false);
      },
    );
  }

  function onKeyDown(e: KeyboardEvent<HTMLButtonElement>) {
    const step = arrowStep(e);
    if (!step) return;
    e.preventDefault();
    const from = e.currentTarget.getBoundingClientRect();
    moveTo({ x: from.x + step[0], y: from.y + step[1] }, false);
  }

  function onClick() {
    if (dragged.current) dragged.current = false; // the end of a drag, not a click
    else onOpen();
  }

  return { dragging, handlers: { onPointerDown, onKeyDown, onClick } };
}
