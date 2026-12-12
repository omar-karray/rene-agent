"use client";

import { useCallback, useEffect, useMemo, useReducer, useRef, useState, type PointerEvent } from "react";
import { cn } from "@/lib/utils";
import { EIGHT, EIGHT_FROM_PX, FOUR, petalStyle } from "./rene-geometry";
import { finishLoops, loopsSettled, loopStart, resumeLoops, stepLoop } from "./rene-loop";

/*
 * René's mark as inline SVG: the eight from 24 px, the four below (rene-geometry.ts), at rest or playing its state's
 * loop. The owner's sealed set (2026-12-12; the ids are variants.json's) lives in globals.css, « René's mark »:
 * - the eight, working or waiting: `waiting-b` (ease + stagger, 3.6 s a turn), `.rene-think-b`;
 * - the four, working or waiting: the slow wave (`waiting-small-wave`, 2 s a turn), `.rene-wave`;
 * - the four in the chat launcher, hovered: `extra-hover-wave`, the same wave from rest (`hover`, `useReneHover`);
 * - the four once beside « Envoyée dans Plane »: `extra-sent`, `.rene-sent` (`ReneSent`).
 * Back to rest, the loop finishes the cycle it is in (rene-loop.ts): no petal snaps. Asked again before it ends, the
 * same loop carries on where it is.
 */

/** What the mark says: at rest, René working (reading, thinking, writing), René waiting on the PO. */
export type ReneMotion = "rest" | "working" | "waiting";

/**
 * Each state's loop, on the eight and on the four. Working and waiting play the same today (the owner's picks); both
 * names stay because they mean different things, and the owner may split them: that is one line here.
 */
const LOOPS: Record<Exclude<ReneMotion, "rest">, { eight: string; four: string }> = {
  working: { eight: "rene-think-b", four: "rene-wave" },
  waiting: { eight: "rene-think-b", four: "rene-wave" },
};

/** The launcher's hover (`extra-hover-wave`): the wave from rest, on the four, while `rene-play` is on. */
const HOVER_LOOP = "rene-hover-wave rene-play";

/** The class of the loop a motion plays at a size (or the hover's, at rest), or null at rest. */
export function loopOf(motion: ReneMotion, size: number, hover = false): string | null {
  if (motion !== "rest") return size >= EIGHT_FROM_PX ? LOOPS[motion].eight : LOOPS[motion].four;
  return hover ? HOVER_LOOP : null;
}

export type ReneMarkProps = {
  /** Its size in px: the eight from 24 px, the four below. */
  size?: number;
  motion?: ReneMotion;
  /** `ai`: René's violet (`--ai`, the product's default); `current`: the text colour around it. */
  tone?: "ai" | "current";
  /** Its accessible name (`role="img"`); without one the mark is decorative, beside visible text. */
  label?: string;
  /** The pointer is on its host (the chat launcher, `useReneHover`): the hover wave plays while the mark is at rest. */
  hover?: boolean;
  className?: string;
};

/** René's mark: the eight or the four by size, at rest or with the loop of its state, stopping on a cycle's end. */
export function ReneMark({ size = 16, motion = "rest", tone = "ai", label, hover = false, className }: ReneMarkProps) {
  const eight = size >= EIGHT_FROM_PX;
  const petals = eight ? EIGHT : FOUR;
  const want = loopOf(motion, size, hover);
  const [loop, dispatch] = useReducer(stepLoop, want, loopStart);
  const svg = useRef<SVGSVGElement>(null);
  const wasStopping = useRef(false);

  useEffect(() => dispatch({ type: "want", loop: want }), [want]);
  useEffect(() => {
    const el = svg.current;
    if (loop.stopping) {
      // back to rest: every petal finishes the cycle it is in; nothing running (less motion asked) rests at once
      if (!el || finishLoops(el) === 0) dispatch({ type: "cycleEnd" });
    } else if (wasStopping.current && el) {
      resumeLoops(el); // asked again before the cycle ended: it loops on from where it is
    }
    wasStopping.current = loop.stopping;
  }, [loop.stopping]);

  return (
    <svg
      // a new take (the loop asked again while it was finishing) restarts its animations
      key={loop.take}
      ref={svg}
      viewBox={eight ? "0 0 64 64" : "0 0 24 24"}
      width={size}
      height={size}
      fill="currentColor"
      data-shape={eight ? "eight" : "four"}
      data-motion={motion}
      data-stopping={loop.stopping || undefined}
      className={cn("rene-mark shrink-0", tone === "ai" && "text-ai", loop.playing, className)}
      onAnimationEnd={(e) => {
        if (loop.stopping && loopsSettled(e.currentTarget)) dispatch({ type: "cycleEnd" });
      }}
      {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}
    >
      {petals.map((p) => (
        <path key={p.d} className={`rene-petal ${p.group}`} style={petalStyle(p)} d={p.d} />
      ))}
    </svg>
  );
}

/**
 * The mark as an icon, sized by its classes like the lucide icons it replaces (a Button's `[&_svg]` rules, a
 * `size-3`): the four, in the text colour around it, decorative.
 */
export function ReneIcon({ className }: { className?: string; "aria-hidden"?: boolean }) {
  return <ReneMark size={16} tone="current" className={className} />;
}

/**
 * Sent (`extra-sent`): the four's one settle pulse, all petals together (a nod, not work), played once as it shows,
 * beside « Envoyée dans Plane ». Less motion asked: the still four.
 */
export function ReneSent({ size = 16, className }: { size?: number; className?: string }) {
  return <ReneMark size={Math.min(size, EIGHT_FROM_PX - 1)} className={cn("rene-sent", className)} />;
}

/**
 * The launcher's hover (`extra-hover-wave`, the port's `reneHover`): spread `bind` on the host, pass `hover` to its
 * mark. A mouse only: a touch is a press, not a hover. Leaving lets the wave finish its pass (ReneMark's clean stop).
 */
export function useReneHover(): {
  hover: boolean;
  bind: { onPointerEnter: (e: PointerEvent) => void; onPointerLeave: () => void };
} {
  const [hover, setHover] = useState(false);
  const onPointerEnter = useCallback((e: PointerEvent) => {
    if (e.pointerType === "mouse") setHover(true);
  }, []);
  const onPointerLeave = useCallback(() => setHover(false), []);
  const bind = useMemo(() => ({ onPointerEnter, onPointerLeave }), [onPointerEnter, onPointerLeave]);
  return { hover, bind };
}
