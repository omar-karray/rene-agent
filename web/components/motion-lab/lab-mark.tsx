import type { CSSProperties, Ref } from "react";
import { cn } from "@/lib/utils";
import { MARKS, variant, type Shape, type VariantId } from "./variants";

/*
 * René's mark as the port writes it (variants.json `marks.eight` / `marks.four`: every petal its own path with its base
 * as transform-origin, `--i`, `--k`, `pathLength="1"`, the wrapper <g> for the whole-mark motions), with one variant's
 * class on the <svg> (rene-motion.css). `play` is the mark's take: a new value remounts the <svg>, which restarts its
 * CSS animations (Replay, and Start after a Stop).
 */

/** The classes a variant puts on the <svg>; none at rest, and none for a loop when less motion is asked. */
export function markClass(id: VariantId | null, reduced: boolean): string {
  if (id === null) return "";
  const v = variant(id);
  return reduced && v.loop ? "" : v.class;
}

/** What the mark does now: a loop, a one-shot, or nothing. */
export function markMotion(id: VariantId | null, reduced: boolean): "loop" | "once" | "rest" {
  if (id === null) return "rest";
  const v = variant(id);
  if (!v.loop) return "once";
  return reduced ? "rest" : "loop";
}

export function LabMark({
  shape,
  variantId,
  size,
  reduced = false,
  play = 0,
  tone = "ai",
  className,
  svgRef,
}: {
  shape: Shape;
  variantId: VariantId | null;
  size: number;
  reduced?: boolean;
  play?: number;
  /** `ai`: René's violet (`--ai`); `current`: the text colour around it. */
  tone?: "ai" | "current";
  className?: string;
  svgRef?: Ref<SVGSVGElement>;
}) {
  const mark = MARKS[shape];
  return (
    <svg
      key={`${variantId ?? "rest"}-${play}`}
      ref={svgRef}
      className={cn("rene-mark", markClass(variantId, reduced), tone === "ai" && "text-ai", "shrink-0", className)}
      viewBox={mark.viewBox}
      fill="currentColor"
      aria-hidden="true"
      width={size}
      height={size}
      data-shape={shape}
      data-variant={variantId ?? "rest"}
      data-motion={markMotion(variantId, reduced)}
      data-play={play}
    >
      <g className={mark.wrapClass}>
        {mark.petals.map((p) => (
          <path
            key={p.d}
            className={p.className}
            pathLength={1}
            style={{ transformOrigin: p.origin, ["--i" as string]: p.i, ["--k" as string]: p.k } as CSSProperties}
            d={p.d}
          />
        ))}
      </g>
    </svg>
  );
}
