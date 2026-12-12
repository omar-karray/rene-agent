import type { CSSProperties } from "react";
import { cn } from "@/lib/utils";

/*
 * René's mark (owner's pick, 2026-12-11: « Even 3.2, thin »; the port spec is brand/motion/SPEC.md). Petals are vesicas,
 * two circular arcs of one radius from a base on an inner circle (r 0.26) to a tip on the outer one (r 1):
 * - the eight (24 px and up): eight petals, one every 45°, length 3.2 × width, in a 0 0 64 64 box;
 * - the four (20 px and below): the four diagonals at 2.6 × width, fitted to their own 0 0 24 24 box, so they read as
 *   four leaves at 12 px and not as an ×.
 * Every motion is a scale of a petal about its own base (or an opacity), so every frame stays two arcs. The keyframes
 * live in globals.css (« René's mark »), with `transform-box: view-box` so each petal's origin reads in box units.
 */

/** What the mark says: at rest, René working (reading, thinking, writing), René waiting on the PO. */
export type ReneMotion = "rest" | "working" | "waiting";

/**
 * The loop each state plays on the eight (globals.css): G · relay with a soft landing for work, B · ease + stagger for
 * the wait. The owner has not confirmed the split: swapping is one word here. The four always plays the slow wave (a
 * trade at 12 px reads as a flicker).
 */
const EIGHT_LOOP: Record<Exclude<ReneMotion, "rest">, string> = {
  working: "rene-think-g",
  waiting: "rene-think-b",
};
const FOUR_LOOP = "rene-wave";

/** Below this size the mark is the four. */
export const EIGHT_FROM_PX = 24;

export type Petal = {
  /** `cross` / `diag` on the eight (which group trades), `pa` / `pb` on the four (opposite pairs). */
  group: "cross" | "diag" | "pa" | "pb";
  /** Its index in its group, clockwise from the top: the stagger's and the wave's step (`--k`). */
  k: number;
  /** Its base, the point it scales about, in box units. */
  origin: readonly [number, number];
  d: string;
};

const f3 = (n: number) => n.toFixed(3);

/** One petal of length `L` and ratio `q`, from `base` to `tip`: `M base A ρ ρ 0 0 1 tip A ρ ρ 0 0 1 base Z`. */
function vesica(base: readonly [number, number], tip: readonly [number, number], L: number, q: number): string {
  const h = L / (2 * q);
  const rho = f3(((L * L) / 4 + h * h) / (2 * h));
  const B = `${f3(base[0])} ${f3(base[1])}`;
  return `M${B}A${rho} ${rho} 0 0 1 ${f3(tip[0])} ${f3(tip[1])}A${rho} ${rho} 0 0 1 ${B}Z`;
}

/** Petals at `angles` (degrees, 0° right, clockwise) about centre `c`, outer radius `R`, inner 0.26 R, ratio `q`. */
function ring(c: number, R: number, q: number, angles: readonly number[], groups: (i: number) => Petal["group"]): Petal[] {
  const r0 = 0.26;
  const L = (1 - r0) * R;
  return angles.map((deg, i) => {
    const a = (deg * Math.PI) / 180;
    const base = [c + r0 * R * Math.cos(a), c + r0 * R * Math.sin(a)] as const;
    const tip = [c + R * Math.cos(a), c + R * Math.sin(a)] as const;
    const origin = [Number(f3(base[0])), Number(f3(base[1]))] as const;
    return { group: groups(i), k: 0, origin, d: vesica(base, tip, L, q) };
  });
}

/** The eight in 0 0 64 64: petal 0 up, clockwise; cross petals (0, 2, 4, 6) and diagonals (1, 3, 5, 7) get k 0…3. */
export const EIGHT: readonly Petal[] = ring(32, 30, 3.2, [270, 315, 0, 45, 90, 135, 180, 225], (i) =>
  i % 2 ? "diag" : "cross",
).map((p, i) => ({ ...p, k: Math.floor(i / 2) }));

/** The four in 0 0 24 24 (margin 1): top-right, bottom-right, bottom-left, top-left; k 0…3 for the wave. */
export const FOUR: readonly Petal[] = ring(12, 11 * Math.SQRT2, 2.6, [315, 45, 135, 225], (i) => (i % 2 ? "pb" : "pa")).map(
  (p, i) => ({ ...p, k: i }),
);

/** The petal's own style: its base as the transform origin (box units) and its step. */
export function petalStyle(p: Petal): CSSProperties {
  return { transformOrigin: `${p.origin[0]}px ${p.origin[1]}px`, ["--k" as string]: p.k };
}

export type ReneMarkProps = {
  /** Its size in px: the eight from 24 px, the four below. */
  size?: number;
  motion?: ReneMotion;
  /** `ai`: René's violet (`--ai`, the product's default); `current`: the text colour around it. */
  tone?: "ai" | "current";
  /** Its accessible name (`role="img"`); without one the mark is decorative, beside visible text. */
  label?: string;
  className?: string;
};

/** René's mark as inline SVG: the eight or the four by size, at rest or with the loop of its state. */
export function ReneMark({ size = 16, motion = "rest", tone = "ai", label, className }: ReneMarkProps) {
  const eight = size >= EIGHT_FROM_PX;
  const petals = eight ? EIGHT : FOUR;
  const loop = motion === "rest" ? null : eight ? EIGHT_LOOP[motion] : FOUR_LOOP;
  return (
    <svg
      viewBox={eight ? "0 0 64 64" : "0 0 24 24"}
      width={size}
      height={size}
      fill="currentColor"
      data-shape={eight ? "eight" : "four"}
      data-motion={motion}
      className={cn("rene-mark shrink-0", tone === "ai" && "text-ai", loop, className)}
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
