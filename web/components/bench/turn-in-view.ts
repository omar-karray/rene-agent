"use client";

import { useEffect, useRef, type RefObject } from "react";
import { settled, turnScrollTop } from "@/lib/turn-scroll";

/*
 * « Scroll a turn into view », one helper for both chats (owner, 2026-12-11: chat B in « Both » ran to the end of its
 * text instead of the selected question's turn, and the turn could land under the header). A new `key` (the click's
 * tick) brings the turn's top just below the pane's header, measured (`lib/turn-scroll.ts`), smoothly, within the
 * chat's own scroll container, never the page. The turn then stays pinned there while the pane resizes (a divider
 * drag, a fold), its content loads or something else scrolls it (the thread's own « keep to the bottom » as a reload
 * lands): each is re-checked once per frame. The PO's own scroll (wheel, touch, keys, a press in the container) lets
 * go of it.
 */

/** The chat's scroll container and the turn's first element in it. */
export type TurnTarget = { container: HTMLElement; turn: HTMLElement };

/** How long the first, smooth move may take: corrections inside it stay smooth, later ones are instant. */
const SMOOTH_MS = 700;
const INTENTS = ["wheel", "touchstart", "keydown", "pointerdown"] as const;

/** Where `container` goes to show `turn` just below its pane's header (`data-pane-header`, components/workspace/pane.tsx). */
export function turnTarget({ container, turn }: TurnTarget): number {
  const box = container.getBoundingClientRect();
  const header = container.closest("[data-pane]")?.querySelector("[data-pane-header]");
  return turnScrollTop({
    scrollTop: container.scrollTop,
    scrollHeight: container.scrollHeight,
    clientHeight: container.clientHeight,
    containerTop: box.top,
    turnTop: turn.getBoundingClientRect().top,
    headerBottom: header ? header.getBoundingClientRect().bottom : null,
    gap: Number.parseFloat(getComputedStyle(container).paddingTop) || 0,
  });
}

/**
 * Brings the turn `locate` finds into view when `key` changes (and `ready` says the thread holds it), then keeps it
 * there until the PO scrolls. `onShown` gets the turn once, as it is first brought into view (to mark it).
 */
export function useTurnInView(
  frame: RefObject<HTMLElement | null>,
  key: number | null,
  ready: boolean,
  locate: (frame: HTMLElement) => TurnTarget | null,
  onShown?: (turn: HTMLElement) => void,
): void {
  const latest = useRef({ locate, onShown });
  useEffect(() => {
    latest.current = { locate, onShown };
  });
  const done = useRef<number | null>(null); // the key already brought into view

  useEffect(() => {
    const root = frame.current;
    if (key === null || !ready || done.current === key || !root) return;
    const first = latest.current.locate(root);
    if (!first) return;
    done.current = key;
    const { container } = first;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const started = performance.now();
    let aim = turnTarget(first);
    let distance = Math.abs(container.scrollTop - aim);
    let handle: number | null = null;

    container.scrollTo({ top: aim, behavior: still ? "auto" : "smooth" });
    latest.current.onShown?.(first.turn);

    const check = () => {
      handle = null;
      const found = latest.current.locate(root);
      if (!found || found.container !== container) return;
      const next = turnTarget(found);
      const now = Math.abs(container.scrollTop - next);
      if (!still && performance.now() - started < SMOOTH_MS) {
        // The first move is still on its way: steer it only if its aim moved or something pushed the scroll away.
        if (!settled(next, aim) || now > distance + 1) container.scrollTo({ top: next, behavior: "smooth" });
      } else if (!settled(container.scrollTop, next)) {
        container.scrollTo({ top: next, behavior: "auto" });
      }
      aim = next;
      distance = Math.abs(container.scrollTop - next);
    };
    const again = () => {
      if (handle === null) handle = requestAnimationFrame(check);
    };

    const sizes = new ResizeObserver(again);
    sizes.observe(container);
    for (const child of Array.from(container.children)) sizes.observe(child);
    const content = new MutationObserver(again);
    content.observe(container, { childList: true, subtree: true, characterData: true });
    container.addEventListener("scroll", again, { passive: true });
    const stop = () => {
      sizes.disconnect();
      content.disconnect();
      container.removeEventListener("scroll", again);
      for (const intent of INTENTS) container.removeEventListener(intent, stop);
      if (handle !== null) cancelAnimationFrame(handle);
      handle = null;
    };
    for (const intent of INTENTS) container.addEventListener(intent, stop, { passive: true });
    return stop;
  }, [frame, key, ready]);
}
