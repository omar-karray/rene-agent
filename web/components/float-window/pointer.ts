import type { PointerEvent } from "react";

/*
 * The floating windows' pointer moves (René's window and its pill, the activity window and its strip): a press
 * followed until it is released.
 */

/** Follows a pointer from `e` until it is released: `onMove(dx, dy)` on each move, `onEnd` once. */
export function track(e: PointerEvent<HTMLElement>, onMove: (dx: number, dy: number) => void, onEnd: () => void) {
  const x = e.clientX;
  const y = e.clientY;
  const move = (ev: globalThis.PointerEvent) => onMove(ev.clientX - x, ev.clientY - y);
  const end = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", end);
    window.removeEventListener("pointercancel", end);
    onEnd();
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", end);
  window.addEventListener("pointercancel", end);
}

/** The viewport now, read in the browser at the moment of a move. */
export const currentViewport = () => ({ width: window.innerWidth, height: window.innerHeight });
